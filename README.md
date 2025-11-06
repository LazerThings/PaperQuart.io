# PaperQuart.io

A multiplayer Paper.io clone built with Quart 0.20.0 and Hypercorn 0.17.3.

## Features

- **Full Multiplayer**: Real-time gameplay using WebSockets
- **Two Lobbies**: Choose between Lobby 1 or Lobby 2, each with its own circular map
- **Player Customization**: Choose your username and one of 10 pastel colors
- **Paper.io Mechanics**:
  - Expand your territory by drawing trails
  - Close loops to claim new territory
  - Eliminate opponents by crossing their trails
  - Protect your trail from other players
- **Canvas 2D Rendering**: Smooth gameplay rendered on HTML5 Canvas
- **Fun Design**: Pill buttons with thick black borders on a clean white background

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

## Running the Game

Start the server with Hypercorn:

```bash
hypercorn app:app --bind 0.0.0.0:5000
```

Or use Quart's development server:

```bash
python app.py
```

Then open your browser to `http://localhost:5000`

## How to Play

1. Select a lobby (Lobby 1 or Lobby 2)
2. Enter your username
3. Choose your color from the palette
4. Click PLAY to join the game
5. Move your mouse to control your player
6. Expand your territory by moving outside your safe zone
7. Return to your territory to claim the enclosed area
8. Avoid other players' trails and protect your own!

## Game Rules

- Your colored area is your safe territory
- Moving outside creates a trail behind you
- Connecting your trail back to your territory claims new area
- If another player crosses your trail while you're outside, you're eliminated
- You can eliminate others by crossing their trails
- The goal is to control as much territory as possible

## Technical Details

- **Backend**: Quart (async Python web framework)
- **WebSockets**: Built-in Quart WebSocket support
- **Frontend**: HTML5 Canvas 2D rendering
- **Game Loop**: 60 ticks per second server-side updates
- **Map Size**: 800x800 pixels per lobby
- **Player Speed**: 3 pixels per tick

## Project Structure

```
PaperQuart.io/
├── app.py              # Main Quart application with game logic
├── templates/
│   └── index.html      # Frontend HTML, CSS, and JavaScript
├── requirements.txt    # Python dependencies
└── README.md          # This file
```

## Development

The game uses:
- Quart for the async web server
- WebSockets for real-time communication
- Canvas 2D API for rendering
- Server-side game state management
- Collision detection and territory calculations

Enjoy playing PaperQuart.io!
