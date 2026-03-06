# Sparta Minutes

Sparta A, B, and U19 playing-minutes dashboard sourced from Transfermarkt.

## What it does

- Scrapes full-season usage
- Scrapes last 4 and last 6 completed matches
- Builds scatterplot PNGs
- Builds a dashboard page
- Publishes the site weekly through GitHub Pages

## Local usage

Refresh the data:

```bash
python3 refresh_sparta_app.py --python /Library/Developer/CommandLineTools/usr/bin/python3
```

Run the local app:

```bash
python3 sparta_app.py --port 8000
```

## Deploy

The repository includes `.github/workflows/deploy-pages.yml`.

Once the repository is pushed to GitHub and Pages is enabled, the workflow:

- refreshes the Sparta data weekly
- rebuilds the site
- deploys it to GitHub Pages
