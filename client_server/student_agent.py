"""
Student Agent Implementation for River and Stones Game

This file contains the essential utilities and template for implementing your AI agent.
Your task is to complete the StudentAgent class with intelligent move selection.

Game Rules:
- Goal: Get 4 of your stones into the opponent's scoring area
- Pieces can be stones or rivers (horizontal/vertical orientation)  
- Actions: move, push, flip (stone↔river), rotate (river orientation)
- Rivers enable flow-based movement across the board

Your Task:
Implement the choose() method in the StudentAgent class to select optimal moves.
You may add any helper methods and modify the evaluation function as needed.
"""

import random
import copy
from typing import List, Dict, Any, Optional, Tuple
from abc import ABC, abstractmethod
import math
import time

WIN_COUNT = 4

def opponent(p):
    return 'circle' if p == 'square' else 'square'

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
    
def get_river_flow_destinations(board:List[List[Optional[Piece]]],
                                rx:int, ry:int, sx:int, sy:int, player:str,
                                rows:int, cols:int, score_cols:List[int],
                                river_push:bool=False) -> List[Tuple[int,int]]:
    destinations=[]; visited=set(); queue=[(rx,ry)]
    while queue:
        x,y = queue.pop(0)
        if (x,y) in visited or not in_bounds(x,y,rows,cols): continue
        visited.add((x,y))
        cell = board[y][x]
        if river_push and x==rx and y==ry:
            cell = board[sy][sx]
        if cell is None:
            if is_opponent_score_cell(x,y,player,rows,cols,score_cols):
                # block entering opponent score
                pass
            else:
                destinations.append((x,y))
            continue
        if cell.side != "river":
            continue
        dirs = [(1,0),(-1,0)] if cell.orientation == "horizontal" else [(0,1),(0,-1)]
        for dx,dy in dirs:
            nx, ny = x+dx, y+dy
            while in_bounds(nx,ny,rows,cols):
                if is_opponent_score_cell(nx,ny,player,rows,cols,score_cols):
                    break
                next_cell = board[ny][nx]
                if next_cell is None:
                    destinations.append((nx,ny)); nx += dx; ny += dy; continue
                if nx==sx and ny==sy:
                    nx += dx; ny += dy; continue
                if next_cell.side == "river":
                    queue.append((nx,ny)); break
                break
    out=[]; seen=set()
    for d in destinations:
        if d not in seen:
            seen.add(d); out.append(d)
    return out

    
def check_win(board:List[List[Optional[Piece]]], rows:int, cols:int, score_cols:List[int]) -> Optional[str]:
    top = top_score_row(); bot = bottom_score_row(rows)
    ccount=0; scount=0
    for x in score_cols:
        if in_bounds(x, top, rows, cols):
            p = board[top][x]; 
            if p and p.owner=="circle" and p.side=="stone": ccount+=1
        if in_bounds(x, bot, rows, cols):
            q = board[bot][x]
            if q and q.owner=="square" and q.side=="stone": scount+=1
    if ccount >= WIN_COUNT: return "circle"
    if scount >= WIN_COUNT: return "square"
    return None

# ==================== GAME UTILITIES ====================
# Essential utility functions for game state analysis

def in_bounds(x: int, y: int, rows: int, cols: int) -> bool:
    """Check if coordinates are within board boundaries."""
    return 0 <= x < cols and 0 <= y < rows

def score_cols_for(cols: int) -> List[int]:
    """Get the column indices for scoring areas."""
    w = 4
    start = max(0, (cols - w) // 2)
    return list(range(start, start + w))

def top_score_row() -> int:
    """Get the row index for Circle's scoring area."""
    return 2

def bottom_score_row(rows: int) -> int:
    """Get the row index for Square's scoring area."""
    return rows - 3

def is_opponent_score_cell(x: int, y: int, player: str, rows: int, cols: int, score_cols: List[int]) -> bool:
    """Check if a cell is in the opponent's scoring area."""
    if player == "circle":
        return (y == bottom_score_row(rows)) and (x in score_cols)
    else:
        return (y == top_score_row()) and (x in score_cols)

def is_own_score_cell(x: int, y: int, player: str, rows: int, cols: int, score_cols: List[int]) -> bool:
    """Check if a cell is in the player's own scoring area."""
    if player == "circle":
        return (y == top_score_row()) and (x in score_cols)
    else:
        return (y == bottom_score_row(rows)) and (x in score_cols)

def get_opponent(player: str) -> str:
    """Get the opponent player identifier."""
    return "square" if player == "circle" else "circle"

# ==================== MOVE GENERATION HELPERS ====================
def compute_valid_targets(board:List[List[Optional[Piece]]],
                          sx:int, sy:int, player:str,
                          rows:int, cols:int, score_cols:List[int]) -> Dict[str,Any]:
    if not in_bounds(sx,sy,rows,cols):
        return {'moves': set(), 'pushes': []}
    p = board[sy][sx]
    if p is None or p.owner != player:
        return {'moves': set(), 'pushes': []}
    moves=set(); pushes=[]
    dirs=[(1,0),(-1,0),(0,1),(0,-1)]
    for dx,dy in dirs:
        tx,ty = sx+dx, sy+dy
        if not in_bounds(tx,ty,rows,cols): continue
        # block entering opponent score cell
        if is_opponent_score_cell(tx,ty,player,rows,cols,score_cols):
            continue
        target = board[ty][tx]
        if target is None:
            moves.add((tx,ty))
        elif target.side == "river":
            flow = get_river_flow_destinations(board, tx, ty, sx, sy, player, rows, cols, score_cols)
            for d in flow: moves.add(d)
        else:
            # stone occupied
            if p.side == "stone":
                px,py = tx+dx, ty+dy
                if in_bounds(px,py,rows,cols) and board[py][px] is None and not is_opponent_score_cell(px,py,p.owner,rows,cols,score_cols):
                    pushes.append(((tx,ty),(px,py)))
            else:
                pushed_player = target.owner
                flow = get_river_flow_destinations(board, tx, ty, sx, sy, pushed_player, rows, cols, score_cols, river_push=True)
                for d in flow:
                    if not is_opponent_score_cell(d[0],d[1],pushed_player,rows,cols,score_cols):
                        pushes.append(((tx,ty),(d[0],d[1])))
    return {'moves': moves, 'pushes': pushes}
def get_valid_moves_for_piece(board, x: int, y: int, player: str, rows: int, cols: int, score_cols: List[int]) -> List[Dict[str, Any]]:
    """
    Generate all valid moves for a specific piece.
    
    Args:
        board: Current board state
        x, y: Piece position
        player: Current player
        rows, cols: Board dimensions
        score_cols: Scoring column indices
    
    Returns:
        List of valid move dictionaries
    """
    moves = []
    piece = board[y][x]
    
    if piece is None or piece.owner != player:
        return moves
    
    directions = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    
    if piece.side == "stone":
        # Stone movement
        for dx, dy in directions:
            nx, ny = x + dx, y + dy
            if not in_bounds(nx, ny, rows, cols):
                continue
            
            if is_opponent_score_cell(nx, ny, player, rows, cols, score_cols):
                continue
            
            if board[ny][nx] is None:
                # Simple move
                moves.append({"action": "move", "from": [x, y], "to": [nx, ny]})
            elif board[ny][nx].owner != player:
                # Push move
                px, py = nx + dx, ny + dy
                if (in_bounds(px, py, rows, cols) and 
                    board[py][px] is None and 
                    not is_opponent_score_cell(px, py, player, rows, cols, score_cols)):
                    moves.append({"action": "push", "from": [x, y], "to": [nx, ny], "pushed_to": [px, py]})
        
        # Stone to river flips
        for orientation in ["horizontal", "vertical"]:
            moves.append({"action": "flip", "from": [x, y], "orientation": orientation})
    
    else:  # River piece
        # River to stone flip
        moves.append({"action": "flip", "from": [x, y]})
        
        # River rotation
        moves.append({"action": "rotate", "from": [x, y]})
    
    return moves
def _can_score_in_one(board: List[List[Any]], x: int, y: int, player: str, rows: int, cols: int, score_cols: List[int]) -> bool:
    targets = compute_valid_targets(board, x, y, player, rows, cols, score_cols)
    for (tx, ty) in targets.get('moves', set()):
        if is_own_score_cell(tx, ty, player, rows, cols, score_cols):
            return True
    for (to_pos, pushed_pos) in targets.get('pushes', []):
        pushed_piece = board[to_pos[1]][to_pos[0]]
        if pushed_piece and pushed_piece.owner == player and is_own_score_cell(pushed_pos[0], pushed_pos[1], player, rows, cols, score_cols):
            return True
            
    return False


def basic_evaluate_board(board: List[List[Any]], player: str, rows: int, cols: int, score_cols: List[int]) -> float:
    my_score = 0.0
    op_score = 0.0
    opponent = get_opponent(player)
    g_row = top_score_row() if player == 'circle' else bottom_score_row(rows)
    o_row = bottom_score_row(rows) if player == 'circle' else top_score_row()
    for y, r in enumerate(board):
        for x, p in enumerate(r):
            if p and p.side == 'stone':
                if p.owner == player:
                    if is_own_score_cell(x, y, player, rows, cols, score_cols):
                        my_score += 1.0
                    else:
                        dist = abs(y - g_row) + min([abs(x-rf) for rf in score_cols])
                        if dist <= 5 and _can_score_in_one(board, x, y, player, rows, cols, score_cols):
                            my_score += 0.75
                        else:
                            my_score += 0.1 / (1 + dist)
                else: 
                    if is_own_score_cell(x, y, opponent, rows, cols, score_cols):
                        op_score += 1.0
                    else:
                        dist = abs(y - o_row) + min([abs(x-rf) for rf in score_cols])
                        if dist <= 5 and _can_score_in_one(board, x, y, opponent, rows, cols, score_cols):
                            op_score += 0.75
                        else:
                            op_score += 0.1 / (1 + dist)

    if my_score >= 4.0: return 1.0 - 0.1*(op_score)
    if op_score >= 4.0: return -1.0 + 0.1*(my_score)
    score_diff = my_score - op_score
    return max(-1.0, min(1.0, score_diff / 4.0)) 

# ==================== BOARD EVALUATION ====================

def count_stones_in_scoring_area(board: List[List[Any]], player: str, rows: int, cols: int, score_cols: List[int]) -> int:
    """Count how many stones a player has in their scoring area."""
    count = 0
    
    if player == "circle":
        score_row = top_score_row()
    else:
        score_row = bottom_score_row(rows)
    
    for x in score_cols:
        if in_bounds(x, score_row, rows, cols):
            piece = board[score_row][x]
            if piece and piece.owner == player and piece.side == "stone":
                count += 1
    
    return count

def fast_copy_board(board: List[List[Any]], rows: int, cols: int) -> List[List[Any]]:
    new_board = [[None for _ in range(cols)] for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            piece = board[r][c]
            if piece is not None:
                new_board[r][c] = piece.copy()
    return new_board

def generate_all_moves(board: List[List[Any]], player: str, rows: int, cols: int, score_cols: List[int]) -> List[Dict[str, Any]]:
    """
    Generates all fully valid and playable moves for a player.
    """
    moves = []
    for y in range(rows):
        for x in range(cols):
            piece = board[y][x]
            if not piece or piece.owner != player:
                continue
            if piece.side == "stone":
                for orientation in ("horizontal", "vertical"):
                    moves.append({"action": "flip", "from": [x, y], "orientation": orientation})
            else:
                moves.append({"action": "flip", "from": [x, y]})
            targets = compute_valid_targets(board, x, y, player, rows, cols, score_cols)
            for (tx, ty) in targets.get('moves', set()):
                moves.append({"action": "move", "from": [x, y], "to": [tx, ty]})
            for (tx, ty), (px, py) in targets.get('pushes', []):
                moves.append({"action": "push", "from": [x, y], "to": [tx, ty], "pushed_to": [px, py]})
            if piece.side == "river":
                moves.append({"action": "rotate", "from": [x, y]})
    return moves
def simulate_move(board: List[List[Any]], move: Dict[str, Any], player: str, rows: int, cols: int, score_cols: List[int]) -> Tuple[bool, Any]:
    """
    Simulate a move on a copy of the board.
    
    Args:
        board: Current board state
        move: Move to simulate
        player: Player making the move
        rows, cols: Board dimensions
        score_cols: Scoring column indices
    
    Returns:
        (success: bool, new_board_state or error_message)
    """
    try:
        from gameEngine import validate_and_apply_move
        board_copy = fast_copy_board(board, rows, cols)
        success, message = validate_and_apply_move(board_copy, move, player, rows, cols, score_cols)
        return success, board_copy if success else message
    except ImportError:
        # Fallback to basic simulation if game engine not available
        return True, fast_copy_board(board, rows, cols)

# ==================== BASE AGENT CLASS ====================

class BaseAgent(ABC):
    """
    Abstract base class for all agents.
    """
    
    def __init__(self, player: str):
        """Initialize agent with player identifier."""
        self.player = player
        self.opponent = get_opponent(player)
    
    @abstractmethod
    def choose(self, board: List[List[Any]], rows: int, cols: int, score_cols: List[int], current_player_time: float, opponent_time: float) -> Optional[Dict[str, Any]]:
        """
        Choose the best move for the current board state.
        
        Args:
            board: 2D list representing the game board
            rows, cols: Board dimensions
            score_cols: List of column indices for scoring areas
        
        Returns:
            Dictionary representing the chosen move, or None if no moves available
        """
        pass

# ==================== STUDENT AGENT IMPLEMENTATION ====================



class StudentAgent(BaseAgent):
    """
    Student Agent Implementation
    
    TODO: Implement your AI agent for the River and Stones game.
    The goal is to get 4 of your stones into the opponent's scoring area.
    
    You have access to these utility 4444444444444444444444444444444444444444444444444444444exxe:
    - generate_all_moves(): Get all legal moves for current player
    - basic_evaluate_board(): Basic position evaluation 
    - simulate_move(): Test moves on board copy
    - count_stones_in_scoring_area(): Count stones in scoring positions
    """
    
    def __init__(self, player: str):
        super().__init__(player)
        # TODO: Add any initialization you need
    def alpha_beta(self,board,depth,alpha,beta,max_player,rows,cols,score_cols):
        win = check_win(board,rows,cols,score_cols)
        if win == self.player:
            return 1.0
        if win == self.opponent:
            return 0.0
        if depth == 0:
            return basic_evaluate_board(board,self.player,rows,cols,score_cols)
        moves = generate_all_moves(board,self.player if max_player else self.opponent,rows,cols,score_cols)
        if len(moves) == 0:
            return basic_evaluate_board(board,self.player,rows,cols,score_cols)
        if max_player:
            maxeval = -1e9
            for move in moves:
                success,new_board = simulate_move(board,move,self.player,rows,cols,score_cols)
                if not success:
                    continue
                eval = self.alpha_beta(new_board,depth-1,alpha,beta,False,rows,cols,score_cols)
                maxeval = max(maxeval,eval)
                alpha = max(alpha,eval)
                if beta <= alpha:
                    break
            return maxeval
        else:
            mineval = 1e9
            for move in moves:
                success,new_board = simulate_move(board,move,self.opponent,rows,cols,score_cols)
                if not success:
                    continue
                eval = self.alpha_beta(new_board,depth-1,alpha,beta,True,rows,cols,score_cols)
                mineval = min(mineval,eval)
                beta = min(beta,eval)
                if beta <= alpha:
                    break
            return mineval
    def choose(self, board: List[List[Any]], rows: int, cols: int, score_cols: List[int], current_player_time: float, opponent_time: float) -> Optional[Dict[str, Any]]:
        """
        Choose the best move for the current board state.
        
        Args:
            board: 2D list representing the game board
            rows, cols: Board dimensions  
            score_cols: Column indices for scoring areas
            
        Returns:
            Dictionary representing your chosen move
        """


        all_moves = generate_all_moves(board, self.player, rows, cols, score_cols)
        if not all_moves:
            return None  
        best_move = None
        best_value = -1e9
        depth = 2
        start_time = time.time()
        final_time = start_time + current_player_time/4
        for move in all_moves:
            success, new_board = simulate_move(board, move, self.player, rows, cols, score_cols)
            if not success:
                continue
            move_value = self.alpha_beta(new_board, depth - 1, -1e9, 1e9, False, rows, cols, score_cols)
            if move_value>best_value:
                best_value = move_value
                best_move = move
            if time.time() > final_time:
                break
        if best_move :
            return best_move
        return random.choice(all_moves)       
        
        # TODO: Replace random selection with your AI algorithm

# ==================== TESTING HELPERS ====================

def test_student_agent():
    """
    Basic test to verify the student agent can be created and make moves.
    """
    print("Testing StudentAgent...")
    
    try:
        from gameEngine import default_start_board, DEFAULT_ROWS, DEFAULT_COLS
        
        rows, cols = DEFAULT_ROWS, DEFAULT_COLS
        score_cols = score_cols_for(cols)
        board = default_start_board(rows, cols)
        
        agent = StudentAgent("circle")
        move = agent.choose(board, rows, cols, score_cols,1.0,1.0)
        
        if move:
            print("✓ Agent successfully generated a move")
        else:
            print("✗ Agent returned no move")
    
    except ImportError:
        agent = StudentAgent("circle")
        print("✓ StudentAgent created successfully")

if __name__ == "_main_":
    # Run basic test when file is executed directly
    test_student_agent()