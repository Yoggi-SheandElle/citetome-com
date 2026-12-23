# citetome.com

Marketing site for [Citetome](https://citetome.com) - evidence-led organic growth audits and human-reviewed improvements for multilingual businesses across Google and AI search.

Hosted on GitHub Pages. Custom domain via Namecheap DNS.

## Structure

- `index.html` - homepage
- `pricing/` - pricing page
- `audit/` - audit request page wired to Citetome's public request and preview endpoints
- `dashboard/` - private customer workspace sign-in
- `favicon.svg` - brand mark
- `CNAME` - GitHub Pages custom domain pin

## Backend

Product API: <https://api.citetome.com> (Fly.io `lhr`).

## Brand

DK-cream / charcoal editorial-tech. Light theme only. No em dashes.

## Site checks

`python tests/check_site.py` (Python 3.12, standard library only) runs on every pull request through `.github/workflows/site-checks.yml`. It fails on a page that does not parse, a missing title, description or canonical link, markup that does not parse, a link, sitemap entry or llms.txt link to a file that is not in the repository, a robots.txt that lets crawlers into the dashboard or shuts any crawler out of the whole site (`Disallow: /`), or a changed CNAME.

## Changes made by CiteTome

CiteTome changes only public pages, `llms.txt`, `robots.txt` and `sitemap.xml`, and in them only the lines a fix approved on the dashboard. It never touches `CNAME`, `dashboard/`, `tests/`, scripts or workflows. Each change arrives as a pull request from a `citetome/fix-<id>-v<version>` branch.

To undo one, with or without the engine running:

1. Not merged yet: close the pull request and delete its branch. Nothing went live.
2. Merged: open the pull request on GitHub, press **Revert**, and merge the revert pull request once the site checks pass. GitHub Pages republishes the old files within minutes.
3. If GitHub offers no Revert button: make a new branch from `main` and revert the commit that landed on `main` (the one shown on the merged pull request, not the commit of the pull request's branch). For a merge commit run `git revert -m 1 <commit>`; for a squash commit run `git revert <commit>`. The undo text CiteTome keeps with the fix names the exact command when it knows which one it was. Push that branch and open a pull request. `main` takes no direct push; merge the pull request once the site checks pass.
