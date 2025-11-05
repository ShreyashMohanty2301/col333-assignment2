import random
import copy
from typing import List, Dict, Any, Optional, Tuple
from abc import ABC, abstractmethod
import math
import time

WIN_COUNT = 4

# ==================== PIECE AND GAME LOGIC (Provided) ====================

class Piece:
    def __init__(self, owner:str, side:str="stone", orientation:Optional[str]=None):
        self.owner = owner
        self.side = side
        self.orientation = orientation if orientation else "horizontal"
    def copy(self): return Piece(self.owner, self.side, self.orientation)
    def to_dict(self): return {"owner":self.owner,"side":self.side,"orientation":self.orientation}
    @staticmethod
    def from_dict(d:Optional[Dict[str,Any]]):
        if d is None: return None
        return Piece(d["owner"], d.get("side","stone"), d.get("orientation","horizontal"))

def get_opponent(player: str) -> str:
    return "square" if player == "circle" else "circle"

def in_bounds(x: int, y: int, rows: int, cols: int) -> bool:
    return 0 <= x < cols and 0 <= y < rows

def score_cols_for(cols: int) -> List[int]:
    w = 4
    start = max(0, (cols - w) // 2)
    return list(range(start, start + w))

def top_score_row() -> int:
    return 2

def bottom_score_row(rows: int) -> int:
    return rows - 3

def is_opponent_score_cell(x: int, y: int, player: str, rows: int, cols: int, score_cols: List[int]) -> bool:
    if player == "circle":
        return (y == bottom_score_row(rows)) and (x in score_cols)
    else:
        return (y == top_score_row()) and (x in score_cols)

def is_own_score_cell(x: int, y: int, player: str, rows: int, cols: int, score_cols: List[int]) -> bool:
    if player == "circle":
        return (y == top_score_row()) and (x in score_cols)
    else:
        return (y == bottom_score_row(rows)) and (x in score_cols)

def check_win(board:List[List[Optional[Piece]]], rows:int, cols:int, score_cols:List[int]) -> Optional[str]:
    top, bot = top_score_row(), bottom_score_row(rows)
    ccount, scount = 0, 0
    for x in score_cols:
        if in_bounds(x, top, rows, cols):
            p = board[top][x]
            if p and p.owner == "circle" and p.side == "stone": ccount += 1
        if in_bounds(x, bot, rows, cols):
            q = board[bot][x]
            if q and q.owner == "square" and q.side == "stone": scount += 1
    if ccount >= WIN_COUNT: return "circle"
    if scount >= WIN_COUNT: return "square"
    return None

# ==================== MOVE SIMULATION AND GENERATION (Provided) ====================

# NOTE: These functions are assumed to be provided in the agent's environment.
# They are included here to make the file self-contained.
from collections import deque

def fast_copy_board(board: List[List[Any]], rows: int, cols: int) -> List[List[Any]]:
    new_board = [[None for _ in range(cols)] for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            piece = board[r][c]
            if piece is not None:
                new_board[r][c] = piece.copy()
    return new_board

def simulate_move(board: List[List[Any]], move: Dict[str, Any], player: str, rows: int, cols: int, score_cols: List[int]) -> Tuple[bool, Any]:
    try:
        from gameEngine import validate_and_apply_move
        board_copy = fast_copy_board(board, rows, cols)
        success, message = validate_and_apply_move(board_copy, move, player, rows, cols, score_cols)
        return success, board_copy if success else message
    except ImportError:
        # This is a simplified fallback and does not validate moves.
        board_copy = fast_copy_board(board, rows, cols)
        fr, to = move['from'], move.get('to')
        if to: board_copy[to[1]][to[0]] = board_copy[fr[1]][fr[0]]
        board_copy[fr[1]][fr[0]] = None
        return True, board_copy

def get_river_flow_destinations(board:List[List[Optional[Piece]]], rx:int, ry:int, sx:int, sy:int, player:str, rows:int, cols:int, score_cols:List[int], river_push:bool=False) -> List[Tuple[int,int]]:
    destinations=set(); visited=set(); queue=deque([(rx,ry)])
    while queue:
        x,y = queue.popleft()
        if (x,y) in visited or not in_bounds(x,y,rows,cols): continue
        visited.add((x,y))
        cell = board[y][x]
        if river_push and x==rx and y==ry: cell = board[sy][sx]
        if cell is None:
            if not is_opponent_score_cell(x,y,player,rows,cols,score_cols): destinations.add((x,y))
            continue
        if cell.side != "river": continue
        dirs = [(1,0),(-1,0)] if cell.orientation == "horizontal" else [(0,1),(0,-1)]
        for dx,dy in dirs:
            nx, ny = x+dx, y+dy
            while in_bounds(nx,ny,rows,cols):
                if is_opponent_score_cell(nx,ny,player,rows,cols,score_cols): break
                next_cell = board[ny][nx]
                if next_cell is None:
                    destinations.add((nx,ny)); nx += dx; ny += dy; continue
                if nx==sx and ny==sy: nx += dx; ny += dy; continue
                if next_cell.side == "river":
                    if (nx,ny) not in visited: queue.append((nx,ny))
                    break
                break
    return list(destinations)

def compute_valid_targets(board: List[List[Any]], sx: int, sy: int, player: str, rows: int, cols: int, score_cols: List[int]) -> Dict[str, Any]:
    p = board[sy][sx]
    moves, pushes = set(), []
    if not p or p.owner != player: return {'moves': moves, 'pushes': pushes}
    dirs = [(1,0),(-1,0),(0,1),(0,-1)]
    for dx,dy in dirs:
        tx,ty = sx+dx, sy+dy
        if not in_bounds(tx,ty,rows,cols) or is_opponent_score_cell(tx,ty,player,rows,cols,score_cols): continue
        target = board[ty][tx]
        if target is None: moves.add((tx,ty))
        elif target.side == "river":
            moves.update(get_river_flow_destinations(board, tx, ty, sx, sy, player, rows, cols, score_cols))
        else:
            if p.side == "stone":
                px,py = tx+dx, ty+dy
                if in_bounds(px,py,rows,cols) and board[py][px] is None and not is_opponent_score_cell(px,py,target.owner,rows,cols,score_cols):
                    pushes.append(((tx,ty),(px,py)))
            else: # River pushing a stone
                pushes.extend([((tx, ty), d) for d in get_river_flow_destinations(board, tx, ty, sx, sy, target.owner, rows, cols, score_cols, river_push=True) if not is_opponent_score_cell(d[0], d[1], target.owner, rows, cols, score_cols)])
    return {'moves': moves, 'pushes': pushes}

def generate_all_moves(board: List[List[Any]], player: str, rows: int, cols: int, score_cols: List[int]) -> List[Dict[str, Any]]:
    all_moves = []
    for y in range(rows):
        for x in range(cols):
            p = board[y][x]
            if not p or p.owner != player: continue
            targets = compute_valid_targets(board, x, y, player, rows, cols, score_cols)
            all_moves.extend([{"action": "move", "from": [x, y], "to": [tx, ty]} for tx, ty in targets.get('moves', set())])
            all_moves.extend([{"action": "push", "from": [x, y], "to": [tx, ty], "pushed_to": [px, py]} for (tx, ty), (px, py) in targets.get('pushes', [])])
            if p.side == "stone":
                all_moves.extend([{"action": "flip", "from": [x, y], "orientation": o} for o in ("horizontal", "vertical")])
            else:
                all_moves.append({"action": "flip", "from": [x, y]})
                all_moves.append({"action": "rotate", "from": [x, y]})
    return all_moves

# ==================== TACTICAL EVALUATION FUNCTION ====================

def _can_score_in_one(board: List[List[Any]], x: int, y: int, player: str, rows: int, cols: int, score_cols: List[int]) -> bool:
    targets = compute_valid_targets(board, x, y, player, rows, cols, score_cols)
    for (tx, ty) in targets.get('moves', set()):
        if is_own_score_cell(tx, ty, player, rows, cols, score_cols): return True
    for (to_pos, pushed_pos) in targets.get('pushes', []):
        pushed_piece = board[to_pos[1]][to_pos[0]]
        if pushed_piece.owner == player and is_own_score_cell(pushed_pos[0], pushed_pos[1], player, rows, cols, score_cols): return True
    return False

def evaluate_board(board: List[List[Any]], player_to_max: str, rows: int, cols: int, score_cols: List[int]) -> float:
    my_score, opponent_score = 0.0, 0.0
    opponent = get_opponent(player_to_max)

    my_goal_row = top_score_row() if player_to_max == 'circle' else bottom_score_row(rows)
    opponent_goal_row = bottom_score_row(rows) if player_to_max == 'circle' else top_score_row()

    winner = check_win(board, rows, cols, score_cols)
    if winner:
        return 1.0 if winner == player_to_max else -1.0

    for y, r in enumerate(board):
        for x, p in enumerate(r):
            if p and p.side == 'stone':
                if p.owner == player_to_max:
                    if is_own_score_cell(x, y, player_to_max, rows, cols, score_cols): my_score += 1.0
                    else:
                        dist = abs(y - my_goal_row)
                        if dist <= 5 and _can_score_in_one(board, x, y, player_to_max, rows, cols, score_cols): my_score += 0.75
                        else: my_score += 0.1 / (1 + dist)
                else:
                    if is_own_score_cell(x, y, opponent, rows, cols, score_cols): opponent_score += 1.0
                    else:
                        dist = abs(y - opponent_goal_row)
                        if dist <= 5 and _can_score_in_one(board, x, y, opponent, rows, cols, score_cols): opponent_score += 0.75
                        else: opponent_score += 0.1 / (1 + dist)
    
    return max(-1.0, min(1.0, (my_score - opponent_score) / 4.0))

# ==================== BASE AGENT CLASS (Provided) ====================

class BaseAgent(ABC):
    def __init__(self, player: str):
        self.player = player
        self.opponent = get_opponent(player)
    
    @abstractmethod
    def choose(self, board: List[List[Any]], rows: int, cols: int, score_cols: List[int], current_player_time: float, opponent_time: float) -> Optional[Dict[str, Any]]:
        pass

# ==================== STUDENT AGENT IMPLEMENTATION ====================

class StudentAgent(BaseAgent):
    """
    An AI agent that uses the Alpha-Beta Pruning algorithm to select the best move.
    """
    
    def choose(self, board: List[List[Any]], rows: int, cols: int, score_cols: List[int], current_player_time: float, opponent_time: float) -> Optional[Dict[str, Any]]:
        
        # A search depth of 2 is a safe starting point.
        # Depth 3 might be too slow depending on the game state.
        search_depth = 2
        
        possible_moves = generate_all_moves(board, self.player, rows, cols, score_cols)
        if not possible_moves:
            return None

        best_move = random.choice(possible_moves)
        best_score = -float('inf')
        alpha = -float('inf')
        beta = float('inf')

        for move in possible_moves:
            success, new_board = simulate_move(board, move, self.player, rows, cols, score_cols)
            if not success: continue

            # The score is from the opponent's perspective, so we call min_value
            score = self.min_value(new_board, search_depth - 1, alpha, beta, rows, cols, score_cols)

            if score > best_score:
                best_score = score
                best_move = move
            
            alpha = max(alpha, score)

        return best_move

    def max_value(self, board, depth, alpha, beta, rows, cols, score_cols):
        if depth == 0 or check_win(board, rows, cols, score_cols) is not None:
            return evaluate_board(board, self.player, rows, cols, score_cols)

        value = -float('inf')
        
        # The player at this state is self.player
        possible_moves = generate_all_moves(board, self.player, rows, cols, score_cols)
        if not possible_moves:
            return evaluate_board(board, self.player, rows, cols, score_cols)

        for move in possible_moves:
            success, new_board = simulate_move(board, move, self.player, rows, cols, score_cols)
            if not success: continue
            
            value = max(value, self.min_value(new_board, depth - 1, alpha, beta, rows, cols, score_cols))
            if value >= beta:
                return value
            alpha = max(alpha, value)
            
        return value

    def min_value(self, board, depth, alpha, beta, rows, cols, score_cols):
        if depth == 0 or check_win(board, rows, cols, score_cols) is not None:
            return evaluate_board(board, self.player, rows, cols, score_cols)

        value = float('inf')
        
        # The player at this state is self.opponent
        possible_moves = generate_all_moves(board, self.opponent, rows, cols, score_cols)
        if not possible_moves:
            return evaluate_board(board, self.player, rows, cols, score_cols)
        
        for move in possible_moves:
            success, new_board = simulate_move(board, move, self.opponent, rows, cols, score_cols)
            if not success: continue

            value = min(value, self.max_value(new_board, depth - 1, alpha, beta, rows, cols, score_cols))
            if value <= alpha:
                return value
            beta = min(beta, value)

        return value