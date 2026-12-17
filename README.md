# BabsonAI Labs Project Budget Monitor

## The Plan

- **User and outside testers.** The app will help a BabsonAI Labs founder decide whether a project can afford its next GPU run. I plan to ask Phil Ahn and Ian Cox at Babson to try it with a sample project and tell me whether it would be useful for budget discussions on the Data Analytics and AI team.
- **What the user does.** The founder selects a project to see its budget, remaining balance, and a chart of spending by category. They then choose a GPU and enter the expected hours to see the estimated cost and how much would be left, or how far over budget the run would take them.
- **Real data.** A Python script will load GPU names and hourly prices in dollars into a `gpu_rates` table from the [Hugging Face Spaces pricing file](https://raw.githubusercontent.com/huggingface/hub-docs/main/docs/hub/spaces-gpus.md).
- **How the tables connect.** A SQL query will join `projects` and `expenses` on `project_id` to total each project's spending against its budget. The selected hourly rate from `gpu_rates`, multiplied by the planned hours, gives the estimated cost of the next run.
- **What AI does.** Using those figures, AI will write a short update the founder can use in a budget meeting. It will explain whether the run fits the budget, by how much, and which category accounts for the most spending so far.

## How to use it

Select a project to see its recorded spending and budget balance. Choose a GPU configuration and the hours you expect to run it, then read the estimated cost and remaining budget. Select **Generate meeting update** for a two-sentence explanation.

Click **Select by voice** and say, for example, “Customer Feedback Pilot, T four medium, for two hundred hours.” Pause between phrases and click **Done speaking** when finished. Review or edit **Your command**, then click **Apply selection**. You can change any one field or all three. Planned hours use quarter-hour increments from 0 to 8,760. You can also type into the command box or use the controls directly.

Run from the repository root:

```sh
uv sync --locked
uv run python db/build.py
uv run marimo run budget_monitor.py
```

Set `OPENROUTER_API_KEY` in your local `.env` or in the Render service’s Environment settings to enable the AI summary. If the instructor specifies a model, set `OPENROUTER_MODEL` to that model ID. To deploy, create a Render Blueprint using this repository and the included [render.yaml](render.yaml).

[Open the live budget monitor](https://project-budget-monitor.onrender.com/).

[Watch the WebEx walkthrough](https://babson.webex.com/recordingservice/sites/babson/recording/6646ea7f6ef44c10a19472b22402ce87/playback).

## The person who tried it

A friend of mine who works as a software developer tried the very first version of the Project Budget Monitor. She wanted to understand the background of the project and asked how the design would work if the lab had 100 or 120 projects instead of 12. She told me it looked plain and felt like there wasn’t much to interact with. After that conversation, I redesigned the dashboard to make the remaining budget easier to spot. I also improved the spending chart so the colored bars made it easier to compare expense categories.

After our call, I saw her using voice commands in Claude. That gave me the idea to let someone say the project name, GPU, and planned hours in my app. After trying several versions of the voice feature, I added the **Your command** text box below the voice button. I wanted the person speaking to see exactly what the app had heard. Now they can pause, finish their sentence, and correct a name or number in the box before clicking **Apply selection** to update the budget estimate.

## How I know these numbers are right

For **Internal Knowledge Search**, Python sums the original expense rows to **$12,666.57**, matching SQL. Against a **$20,000.00** budget, the remaining balance is **$7,333.43**. At the December 13 snapshot price of **$0.40/hour**, 100 hours on an Nvidia T4 - small costs **$40.00**, leaving **$7,293.43** after the proposed run.

Run `uv run python verify_budget.py` to repeat the [independent CSV check](verify_budget.py). It compares every project's budget and expenses to the query the app actually uses. All 12 matched.

## The SQL join and the AI step

The [budget query in the notebook](budget_monitor.py#L74) joins projects and expenses on their shared project ID. A left join keeps projects with no expenses; their spending is zero. Adding expenses before subtracting the total from the project budget prevents counting the budget once per expense. The project selected by the user is passed as a query parameter.

```sql
SELECT p.project_name, p.budget, COALESCE(SUM(e.amount), 0) AS spent
FROM projects AS p
LEFT JOIN expenses AS e ON p.project_id = e.project_id
WHERE p.project_id = ?
GROUP BY p.project_id, p.project_name, p.budget;
```

**Select by voice** lets me set up a run by saying the project, GPU, and hours. The browser’s [speech recognition](voice.html#L118) turns my words into text in **Your command**. I can correct the transcript before I click **Apply selection**. At that point, [JavaScript](voice.html#L157) matches the words to the controls, and the app recalculates the estimate.

**Generate meeting update** is the project’s OpenRouter AI step. When I click it, the [Python cell](budget_monitor.py#L156) sends the model the selected project, GPU, hours, and calculated budget figures. The model writes two sentences I can read aloud in a meeting. They explain whether the run fits, how much money would be left or how far over budget the run would go, and which expense category accounts for the most spending so far. OpenRouter receives the same scenario details whether I selected them by voice or by hand.

I added this step because a project lead has to explain the decision to people who won't read the dashboard, and the numbers alone don't say whether to go ahead. The model only puts the figures into words; the cost and balance on screen come directly from the SQL and Python calculations.

## The verification question

One piece of AI-generated code I asked to change was the voice control. My first command worked. When I tried another project and GPU, the app showed the words I had said, but the dropdowns stayed on my earlier choices. Even after a hard refresh, **Apply selection** stayed disabled. That was how I caught the problem: the transcript looked right, but the budget estimate was still for the previous project.

I wanted to be able to pause, say the number of hours, and check what the app had heard before applying it. In the [voice-command fix](https://github.com/theshubhamshirke-commits/project-budget-monitor/commit/dd7f2d6d3b3b8b2b0dede95af96fcfd86307214a), we added **Done speaking** and made **Your command** editable. When I tried it again, I could finish my sentence, check the project, GPU, and hours, then click **Apply selection** and see the controls and estimate update.

One question about the [generated budget query](budget_monitor.py#L74) was whether a project with no expenses would disappear. Starting with 12 projects and 180 expense rows, the left join returned 182 rows: each expense appeared once, and the two projects with no expenses each appeared once. Grouping returned all 12 projects. Selecting **Customer Feedback Pilot** confirmed its full **$8,000** was available. At **$2.50/hour**, 3,200 hours exactly used the budget, while 3,200.25 hours went **$0.63 over** after rounding the run cost to cents. This checks the affordability decision, including the boundary at zero. The [Python check](verify_budget.py#L14) repeats the project-by-project comparison from the original CSV files.

## Going further

GPU prices can change. The [refresh script](db/refresh_rates.py) downloads the [original Hugging Face Spaces GPU table](https://raw.githubusercontent.com/huggingface/hub-docs/main/docs/hub/spaces-gpus.md), checks the active prices, and replaces the snapshot only after successfully parsing it. On **December 13, 2026 (UTC)** it loaded 18 prices and skipped two hardware rows marked retired. The app shows the download date beside the estimate. Run these commands from the repository root to refresh the rates:

```sh
uv run python db/refresh_rates.py
uv run python db/build.py
```

Project finances come from the original [BabsonAI Labs course database](https://github.com/theshubhamshirke-commits/oim7510/tree/main/projects/db) and are fictional. Hourly prices are published prices for the listed Hugging Face Spaces configurations.

I also added voice input so someone in a budget meeting can say “Customer Feedback Pilot, T4 medium, for 200 hours” in one sentence. When I tested the first version, I realized that seeing the words on screen mattered as much as recognizing them. I added a text box so the user can pause while speaking, check what the app heard, and correct a project name, GPU, or number of hours. Clicking **Apply selection** then updates the controls and recalculates the estimate.
