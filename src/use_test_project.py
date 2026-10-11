"""Import this FIRST in test scripts: their LangSmith traces go to a separate project,
so the main project only shows real conversations (main.py, try_agent.py).

load_dotenv() never overrides a variable that is already set, so this wins over .env.
"""

import os

TEST_PROJECT = "trip-planner-agent-tests"
os.environ["LANGSMITH_PROJECT"] = TEST_PROJECT
