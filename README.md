# chinese_checkers_ai
## Final Project, Track A By 6SidedPlayers

A two-player Chinese Checkers game in Python and Pygame. The board supports single steps, chained hops, undo, and win detection. Play locally, choose an AI opponent, or watch Hop and Weighted Mobility Play each other.

# Running the GUI
Tested on Windows with Python 3.13.2 and Pygame 2.6.1. Run the following commands from the repositort root in Powershell

1. Create a virtual environment.
   ``python -m venv .venv``
2. Install Pygame (if not installed already)
    ``.\.venv/Scripts\python.exe -m pip install pygame=2.6.1``
3. Launch the game.
   ``.\.venv\Scripts\python.exe -m gui.main``
4. You can also run ``main.py``
5. OR in your terminal at the root of the cloned repo run ``python -m gui.main``

Click a marble to highlight its legal destinations, then click a highlighted destination to move. The sidebar lets you choose Hop, Mobility, or AI v AI. In AI v AI, Hop plays Red and Mobility plays Blue. Distance(baseline evaluator) is available in the benchmark runner.

## How the agents choose moves

| Agent | Approach |
| --- | --- |
| Distance | Uses depth-filled minimax and Alpha-beta pruning. Scores progress toward unfilled goal cells relative to the opponent |
| Weighted Mobility | Adds 0.5 point for each net additional marble with a legal move. Its move selector also interrupts detected back-and-forth patterns and priorities legal goal entry when one or two slots remain |
| Hop | Uses breadth-first search to count the minimum hops to each candidate destination. It scores moves using hop count and goal progress, and uses visit history and simulated annealing to vary move selection |

Both agents used the same starting point/metrics in the benchmark. Which covers the agent's move and one opponent's reply. Terminal wins & losses take precedence over heuristic scores.

# Tests and benchmarks
You can attempt to run the benchmarks yourself if you wish. The project checked three board cases: a legal step and rejected occupied landing, a two-hop move that leaves the jumped marbles in place, and a final goal that set the winner.

Running the round-robin test will produce 20 games across ten paired starting positions, with the agents swapping colors within each pair. Each run writes a games' CSV and moves' CSV. Use ``--pairs 1`` and a different output prefix for a quick two-game check instead.

## Run the following in your Powershell
``.\.venv\Scripts\python.exe benchmark.py hop distance --pairs 10 --depth 2 --turn-cap 200 --seed 42 --output hop_distance_20``
``.\.venv\Scripts\python.exe benchmark.py hop mobility --pairs 10 --depth 2 --turn-cap 200 --seed 42 --output hop_mobility_20``
``.\.venv\Scripts\python.exe benchmark.py mobilty distance --pairs 10 --depth 2 --turn-cap 200 --seed 42 --output mobility_distance_20``
