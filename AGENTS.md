# StorageIQ contributor instructions

- Read PROJECT_PLAN.md and PROGRESS.md before extending the project.
- Use the existing isolated Cloud checkout when working in Codex Cloud. Create a worktree only when explicitly requested.
- Use Python 3.12, the project virtual environment and `python -m pytest -q`.
- Keep source URL, collection date, reporting period, methodology and metric classification with every sourced fact.
- Keep synthetic data in temporary test databases. Keep databases, raw exports and secrets out of Git.
- Follow publisher terms and permission limits. Use documented CSV imports when automated access is unavailable.
- Preserve compatible schema versions. Introduce explicit migrations before changing a deployed schema.
- Report prices in INR and declare GST basis. Treat unknown tax basis as unknown in downstream calculations.
