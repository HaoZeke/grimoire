# Changelog

Notable changes to this repository appear in this file.

## [1.0.0] - 2026-12-30

### Added

- Public discovery metadata templates (`src/layouts/default.njk`, `src/partials/head.njk`), `src/llms.txt`, and `src/assets/static/og-card.png`.
- Idempotent archive metadata post-processor (`scripts/enhance_archive.py`) and unit tests (`tests/test_enhance_archive.py`) covering `<html lang="en">`, canonical links, Open Graph and Twitter Card previews, JSON-LD, single `<h1>` normalization, `robots.txt` content signals, and canonical `sitemap.xml` URLs.
- Repository release and verification configuration (`CHANGELOG.md`, `SECURITY.md`, `.editorconfig`, `cog.toml`, `.github/ttech-public-actions`, `.github/workflows/verify.yml`).
