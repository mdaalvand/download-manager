# Download Manager

Download one or more direct file URLs and publish the result as a GitHub release.

## What it does

- Accepts a list of download URLs
- Downloads each URL into `downloads/`
- Produces a release note summary
- Creates a GitHub release from the downloaded files

## Local usage

```bash
python -m pip install -e .
download-manager --urls-file urls.txt --output-dir downloads --json
```

`urls.txt` should contain one direct download URL per line.

## GitHub Actions

Use the `Download And Release` workflow and provide the download URL list in the `download_urls` input.

