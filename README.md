# Grimoire archive

Source repository and archive maintenance tools for [grimoire.science](https://grimoire.science/), a Metalsmith blog covering chemical engineering notes, Linux setups, Jupyter workflows, and course syllabi.

## Publishing route

Netlify serves the live static archive at `https://grimoire.science/` (site `grimoire`, repository branch `master`). Legacy Node 9 and Pandoc 2 dependencies no longer build on current Netlify build images, so archive metadata updates run `scripts/enhance_archive.py` over the rendered static archive while preserving all historical articles, equations, `keybase.txt`, and `p:domain_verify`.

```bash
python3 -m unittest discover -s tests -v
python3 scripts/enhance_archive.py /path/to/rendered-archive
```

## License

Code uses the terms in `CODE_LICENSE` (GPLv3). Original articles use Creative Commons Attribution-NonCommercial-ShareAlike 4.0 (`LICENSE`).
