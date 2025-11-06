import asyncio
import json
import uuid
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Set, Tuple
from quart import Quart, render_template, websocket
import math

app = Quart(__name__)

# Game constants
MAP_SIZE = 800
PLAYER_SIZE = 15
PLAYER_SPEED = 3
TICK_RATE = 60  # Game updates per second
INITIAL_TERRITORY_SIZE = 50

# Pastel colors
PASTEL_COLORS = [
    "#FFB3BA",  # Pink
    "#FFDFBA",  # Peach
    "#FFFFBA",  # Yellow
    "#BAFFC9",  # Mint
    "#BAE1FF",  # Blue
    "#E0BBE4",  # Lavender
    "#FFC8DD",  # Rose
    "#BFD8BD",  # Sage
    "#FFD6A5",  # Apricot
    "#CAFFBF",  # Light Green
]


@dataclass
class Point:
    x: float
    y: float

    def distance_to(self, other: 'Point') -> float:
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)


@dataclass
class Player:
    id: str
    username: str
    color: str
    position: Point
    target_position: Point
    territory: List[List[Point]] = field(default_factory=list)  # List of polygons
    trail: List[Point] = field(default_factory=list)
    alive: bool = True
    score: int = 0

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'color': self.color,
            'position': {'x': self.position.x, 'y': self.position.y},
            'territory': [[{'x': p.x, 'y': p.y} for p in polygon] for polygon in self.territory],
            'trail': [{'x': p.x, 'y': p.y} for p in self.trail],
            'alive': self.alive,
            'score': self.score
        }


@dataclass
class Lobby:
    id: str
    players: Dict[str, Player] = field(default_factory=dict)
    websockets: Dict[str, any] = field(default_factory=dict)

    def get_state(self):
        return {
            'players': [player.to_dict() for player in self.players.values()]
        }


# Game state
lobbies: Dict[str, Lobby] = {
    'lobby1': Lobby(id='lobby1'),
    'lobby2': Lobby(id='lobby2')
}


def point_in_polygon(point: Point, polygon: List[Point]) -> bool:
    """Check if a point is inside a polygon using ray casting algorithm."""
    if len(polygon) < 3:
        return False

    x, y = point.x, point.y
    n = len(polygon)
    inside = False

    p1x, p1y = polygon[0].x, polygon[0].y
    for i in range(1, n + 1):
        p2x, p2y = polygon[i % n].x, polygon[i % n].y
        if y > min(p1y, p2y):
            if y <= max(p1y, p2y):
                if x <= max(p1x, p2x):
                    if p1y != p2y:
                        xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
                    if p1x == p2x or x <= xinters:
                        inside = not inside
        p1x, p1y = p2x, p2y

    return inside


def line_segments_intersect(p1: Point, p2: Point, p3: Point, p4: Point) -> bool:
    """Check if two line segments intersect."""
    def ccw(A: Point, B: Point, C: Point) -> bool:
        return (C.y - A.y) * (B.x - A.x) > (B.y - A.y) * (C.x - A.x)

    return ccw(p1, p3, p4) != ccw(p2, p3, p4) and ccw(p1, p2, p3) != ccw(p1, p2, p4)


def is_point_in_any_territory(point: Point, player: Player) -> bool:
    """Check if a point is in any of the player's territory polygons."""
    for polygon in player.territory:
        if point_in_polygon(point, polygon):
            return True
    return False


def calculate_polygon_area(polygon: List[Point]) -> int:
    """Calculate the area of a polygon using the shoelace formula."""
    if len(polygon) < 3:
        return 0

    area = 0
    for i in range(len(polygon)):
        j = (i + 1) % len(polygon)
        area += polygon[i].x * polygon[j].y
        area -= polygon[j].x * polygon[i].y

    return abs(area) // 2


def create_initial_territory(center_x: float, center_y: float, size: int) -> List[Point]:
    """Create a square initial territory."""
    half_size = size // 2
    return [
        Point(center_x - half_size, center_y - half_size),
        Point(center_x + half_size, center_y - half_size),
        Point(center_x + half_size, center_y + half_size),
        Point(center_x - half_size, center_y + half_size),
    ]


def get_random_spawn_position() -> Tuple[float, float]:
    """Get a random spawn position on the map."""
    import random
    margin = 100
    x = random.randint(margin, MAP_SIZE - margin)
    y = random.randint(margin, MAP_SIZE - margin)
    return x, y


async def game_loop(lobby: Lobby):
    """Main game loop for a lobby."""
    while True:
        await asyncio.sleep(1 / TICK_RATE)

        if not lobby.players:
            continue

        # Update player positions
        for player in list(lobby.players.values()):
            if not player.alive:
                continue

            # Move player towards target position
            dx = player.target_position.x - player.position.x
            dy = player.target_position.y - player.position.y
            distance = math.sqrt(dx * dx + dy * dy)

            if distance > PLAYER_SPEED:
                # Normalize and apply speed
                dx = (dx / distance) * PLAYER_SPEED
                dy = (dy / distance) * PLAYER_SPEED

                new_x = player.position.x + dx
                new_y = player.position.y + dy

                # Clamp to map bounds
                new_x = max(0, min(MAP_SIZE, new_x))
                new_y = max(0, min(MAP_SIZE, new_y))

                player.position.x = new_x
                player.position.y = new_y

                # Check if player is outside their territory
                is_outside = not is_point_in_any_territory(player.position, player)

                if is_outside:
                    # Add to trail
                    if not player.trail or player.position.distance_to(player.trail[-1]) > 5:
                        player.trail.append(Point(player.position.x, player.position.y))
                else:
                    # Player is back in territory
                    if player.trail:
                        # Close the loop and add new territory
                        new_territory = player.trail.copy()
                        new_territory.append(Point(player.position.x, player.position.y))

                        # Merge with existing territory or add as new polygon
                        if new_territory and len(new_territory) >= 3:
                            player.territory.append(new_territory)

                            # Calculate and update score
                            total_area = sum(calculate_polygon_area(poly) for poly in player.territory)
                            player.score = int((total_area / (MAP_SIZE * MAP_SIZE)) * 100)

                        player.trail.clear()

        # Check collisions
        for player in list(lobby.players.values()):
            if not player.alive:
                continue

            # Check if player hits other players' trails
            for other_player in lobby.players.values():
                if player.id == other_player.id or not other_player.alive:
                    continue

                # Check if player hits other's trail
                if other_player.trail:
                    for i in range(len(other_player.trail) - 1):
                        # Check if player position is close to trail segment
                        p1 = other_player.trail[i]
                        p2 = other_player.trail[i + 1]

                        # Simple distance check
                        dist_to_segment = point_to_segment_distance(player.position, p1, p2)
                        if dist_to_segment < PLAYER_SIZE:
                            other_player.alive = False
                            other_player.trail.clear()
                            break

                # Check if other player hits this player's trail
                if player.trail:
                    for i in range(len(player.trail) - 1):
                        p1 = player.trail[i]
                        p2 = player.trail[i + 1]

                        dist_to_segment = point_to_segment_distance(other_player.position, p1, p2)
                        if dist_to_segment < PLAYER_SIZE:
                            player.alive = False
                            player.trail.clear()
                            break

        # Broadcast game state to all players in lobby
        state = lobby.get_state()
        disconnected = []

        for player_id, ws in lobby.websockets.items():
            try:
                await ws.send(json.dumps({'type': 'state', 'data': state}))
            except:
                disconnected.append(player_id)

        # Remove disconnected players
        for player_id in disconnected:
            if player_id in lobby.players:
                del lobby.players[player_id]
            if player_id in lobby.websockets:
                del lobby.websockets[player_id]


def point_to_segment_distance(point: Point, seg_start: Point, seg_end: Point) -> float:
    """Calculate the minimum distance from a point to a line segment."""
    px, py = point.x, point.y
    x1, y1 = seg_start.x, seg_start.y
    x2, y2 = seg_end.x, seg_end.y

    dx = x2 - x1
    dy = y2 - y1

    if dx == 0 and dy == 0:
        return math.sqrt((px - x1) ** 2 + (py - y1) ** 2)

    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))

    closest_x = x1 + t * dx
    closest_y = y1 + t * dy

    return math.sqrt((px - closest_x) ** 2 + (py - closest_y) ** 2)


@app.route('/')
async def index():
    return await render_template('index.html', colors=PASTEL_COLORS)


@app.websocket('/ws/<lobby_id>')
async def ws(lobby_id: str):
    if lobby_id not in lobbies:
        return

    lobby = lobbies[lobby_id]
    player_id = None

    try:
        # Wait for player to join
        data = await websocket.receive()
        message = json.loads(data)

        if message['type'] == 'join':
            player_id = str(uuid.uuid4())
            username = message['username']
            color = message['color']

            # Create player with initial spawn position
            spawn_x, spawn_y = get_random_spawn_position()
            initial_territory = create_initial_territory(spawn_x, spawn_y, INITIAL_TERRITORY_SIZE)

            player = Player(
                id=player_id,
                username=username,
                color=color,
                position=Point(spawn_x, spawn_y),
                target_position=Point(spawn_x, spawn_y),
                territory=[initial_territory],
                score=int((calculate_polygon_area(initial_territory) / (MAP_SIZE * MAP_SIZE)) * 100)
            )

            lobby.players[player_id] = player
            lobby.websockets[player_id] = websocket

            # Send player their ID
            await websocket.send(json.dumps({
                'type': 'joined',
                'playerId': player_id,
                'mapSize': MAP_SIZE
            }))

            # Handle player messages
            while True:
                data = await websocket.receive()
                message = json.loads(data)

                if message['type'] == 'move' and player_id in lobby.players:
                    player = lobby.players[player_id]
                    player.target_position.x = message['x']
                    player.target_position.y = message['y']

    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        # Clean up player on disconnect
        if player_id and player_id in lobby.players:
            del lobby.players[player_id]
        if player_id and player_id in lobby.websockets:
            del lobby.websockets[player_id]


# Start game loops for both lobbies
@app.before_serving
async def startup():
    for lobby in lobbies.values():
        asyncio.create_task(game_loop(lobby))


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
