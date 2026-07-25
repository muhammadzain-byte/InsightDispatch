"""Backward-compatible entry point for InsightDispatch.

Use ``python agent.py`` or the installed ``insightdispatch`` command.
"""

from insightdispatch.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
