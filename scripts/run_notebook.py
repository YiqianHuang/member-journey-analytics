import argparse
import asyncio
from pathlib import Path
import sys

import nbformat
from nbclient import NotebookClient


if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


parser = argparse.ArgumentParser(description="Execute a notebook in place.")
parser.add_argument("notebook", type=Path)
parser.add_argument("--timeout", type=int, default=1800)
args = parser.parse_args()

notebook_path = args.notebook.resolve()
notebook = nbformat.read(notebook_path, as_version=4)
client = NotebookClient(
    notebook,
    timeout=args.timeout,
    kernel_name="python3",
    resources={"metadata": {"path": str(notebook_path.parents[1])}},
    allow_errors=False,
)
client.execute()
nbformat.write(notebook, notebook_path)
print(f"Executed {notebook_path}")
