# BabsonAI Labs Project Budget Monitor

## The Plan

- **User and outside testers.** The app will help a BabsonAI Labs founder decide whether a project can afford its next GPU run. I plan to ask Phil Ahn and Ian Cox at Babson to try it with a sample project and tell me whether it would be useful for budget discussions on the Data Analytics and AI team.
- **What the user does.** The founder selects a project to see its budget, remaining balance, and a chart of spending by category. They then choose a GPU and enter the expected hours to see the estimated cost and how much would be left, or how far over budget the run would take them.
- **Real data.** A Python script will load GPU names and hourly prices in dollars into a `gpu_rates` table from the [Hugging Face Spaces pricing file](https://raw.githubusercontent.com/huggingface/hub-docs/main/docs/hub/spaces-gpus.md).
- **How the tables connect.** A SQL query will join `projects` and `expenses` on `project_id` to total each project's spending against its budget. The selected hourly rate from `gpu_rates`, multiplied by the planned hours, gives the estimated cost of the next run.
- **What AI does.** Using those figures, AI will write a short update the founder can use in a budget meeting. It will explain whether the run fits the budget, by how much, and which category accounts for the most spending so far.

## How to use it

1. Open this folder in a terminal.
2. `uv sync`
3. `uv run marimo run <your-notebook>.py`, with the path to your notebook in place of `<your-notebook>.py`, angle brackets included.
