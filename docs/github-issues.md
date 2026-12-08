# GitHub issue drafts

Give each owner a code contribution and a teammate as reviewer. Copy each issue heading and checklist into a separate issue.

## 1. Board and move generation

**Owner:** Member 1 · **Planned files:** `board.py`, `tests/test_board.py`

- [ ] Agree on the board coordinate system, move representation, starting layout, and goal rules. Expose `legal_moves(state)`, `apply_move(state, move)`, and `winner(state)`.
- [ ] Generate steps and chained hops. Track reached coordinates per moving marble and originating square. Treat its origin as vacated and deduplicate equivalent endpoints.
- [ ] Test steps, blocked landings, multi-hop cycles, unchanged parent states after move application, and wins.

## 2. Search and move ordering

**Owner:** Member 2 · **Planned files:** `search.py`, `tests/test_search.py`

- [ ] Implement alpha–beta search with an interchangeable evaluator, fixed depth, optional move ordering, and counters for nodes expanded and cutoffs.
- [ ] Verify returned scores against plain minimax on small trees. Use consistent tie-breaking and verify returned moves are legal.
- [ ] Add iterative deepening and a legal fallback for the equal-time experiment. Record the last completed depth.

## 3. Distance and positional evaluation

**Owner:** Member 3 · **Planned files:** `evaluation.py`, `tests/test_evaluation.py`

- [ ] Implement both evaluators with the interface `evaluate(state, player)` and shared hex-grid goal distances.
- [ ] Test distance progress and isolate each positional term using small board fixtures.
- [ ] Choose and document the weights using separate development positions. Freeze weights before running the final tournament.

## 4. Baseline, tournament, and terminal demo

**Owner:** Member 4 · **Planned files:** `benchmark.py`, `cli.py`, `README.md`

- [ ] Add a seeded random agent and a match runner with paired starts, swapped sides, and a fixed turn limit.
- [ ] Export per-game outcomes and per-move metrics. Summarize the equal-depth, equal-time, and ordering experiments independently.
- [ ] Add a terminal demo that renders the move and resulting board. Have a teammate verify the README instructions on their laptop.

## If there are three members

Member 1 takes the terminal demo, Member 2 takes the random agent and match runner, and Member 3 takes the tournament configuration, CSV export, and results summary. Each member keeps their original issue and reviews another member's PR.

## Integration checkpoints

1. Agree on rules and interfaces so the search and evaluator can develop against test fixtures.
2. Merge the board, evaluators, and fixed-depth search. Run an end-to-end smoke match and record progress, blockers, and owners for the midpoint report.
3. Run the tournament, rehearse the live demo with every member speaking, and finish the report and individual contribution statements.
