# Evals

Cases for `claude plugin eval` (prompt.md + case.yaml + graders/*.md). Most need network access (OpenStreetMap,
Wikimedia Commons, Esri) and Bash:

    claude plugin eval plugins/tiny-buildings --allow-tools Bash Write Edit --runs 1

`house-from-hints` works offline. Results go to evals/results/ (git-ignored).
