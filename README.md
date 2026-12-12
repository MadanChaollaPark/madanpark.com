# madanpark.com

**A responsive portfolio implemented with HTML, CSS and JavaScript.**

[Live website](https://madanpark.com) · [Current source](site/) · [Automated checks](scripts/check_site.py)

The current website source lives in **`site/`**. The current design was refreshed on 9 November 2026. Older HTML at the repository root is retained as the earlier GitHub Pages implementation.

## Software engineering

- Responsive layouts for project case studies and twelve visual experiments.
- Light/dark themes and JavaScript interactions, including the Patina experiment.
- Semantic document structure, keyboard-accessible navigation and image alternatives.
- Canonical URLs, per-page metadata, sitemap, web manifest and a dedicated 404.
- Automated checks for local links, anchors, assets, metadata and design-route completeness.
- Static asset build output for Cloudflare Workers; no application database required.

## Run and verify

Use Python 3 and Node.js 24.22.0 or newer in the 24.x line for development. CI uses Node.js 24.x.

```sh
npm ci
npm run dev
```

Open [localhost:4173](http://localhost:4173).

The Korean homepage (`/ko/`) has its own design in `site/ko/`. The build and preview use the English pages and the translations in `locales/` to generate the other Korean pages and the full Italian (`/it/`) and French (`/fr/`) versions. When editing the English copy, update the matching translation keys. The generated site includes language links and a multilingual sitemap.

```sh
npm run check
npm run build
```

The check script validates the generated pages in all four languages. The older `scripts/check_links.py` remains for the historical root site. Building writes static assets and configuration to `.cloudflare/output/v1/` without deploying. Use the repository's `./node_modules/.bin/cf` for this output. The older global 1.0 beta expects v0.

## Source map

| Path | Purpose |
| --- | --- |
| `site/index.html` | Current portfolio homepage |
| `site/work/` | EUJobs, ITCCK, GPTandME and CallMeMaybe project pages |
| `site/directions/` | Twelve visual/interaction experiments |
| `site/atelier.css`, `atelier.js`, `portfolio-theme.js` | Current layout, interactive sculpture and theme implementation |
| `site/portfolio.css` | Base styles for the preserved case-study pages |
| `award-redesign-references.json`, `site/colophon/` | Verified four-platform award references and design notes |
| `site/_headers`, `site/_redirects` | Static response policy and redirects |
| `scripts/check_site.py` | Current-site integrity checks |
| `scripts/build.mjs` | Static asset build |
| `cloudflare.config.ts` | Build configuration with an example account fallback |

## Publication boundary

The public configuration omits the deployment account ID. A real deployment requires the operator's own account configuration and authorization. No deployment command is run by the repository's validation workflow.

The root GitHub Pages files remain unchanged by this source publication. The current custom-domain website is served through the existing Cloudflare deployment.

For code-focused project examples, see [EUJobs](https://github.com/MadanChaollaPark/eujobs) and [Gmail migration tools](https://github.com/MadanChaollaPark/gmail-migration-tools).
