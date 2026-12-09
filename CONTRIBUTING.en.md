# Contributing (summary)

Polski (full version): [CONTRIBUTING.md](CONTRIBUTING.md)

- Read [docs/CONCEPTS.md](docs/CONCEPTS.md) first; if you change what a term means, change it there first.
- Run the tests (Python 3.10+, standard library only, no API key, no network): `python3 -m unittest discover -s tests -v`. The privacy "canary" test alone: `python3 tests/test_kanarek.py -v`.
- **Never fetch or commit personal or contact data** (e-mail addresses, names, phone numbers, addresses of subscribers or buyers), API keys, or reports from real accounts. Use made-up data such as `kanarek@example.com`.
- **Read-only:** scripts send GET requests only. A new API endpoint is added only after checking on a live account that its response has no personal data, then adding it to `DOZWOLONE_SCIEZKI` and to the canary test.
- Keep `README.md` (Polish) and `README.en.md` (English) in sync in the same change.
- Add a `CHANGELOG.md` entry for every change.
- `seria_powitalna.py`, `rekomendacje.py` and `raport_pdf.py` are identical in both skills — change both copies.
- Security issues: report privately, see [SECURITY.md](SECURITY.md).
