# LibreOffice translation preview

Read README.md and preview.py before changing the workflow. Keep the tool language-independent, small and usable by translators with an installed LibreOffice release.

- Keep translation repositories separate. Read one locale from --po-dir (default ../review). The default language is kk. Preserve source PO files and fuzzy flags on disk.
- Each run compiles complete MO catalogs from messages.po, including fuzzy entries unless --no-fuzzy is set. Preserve module-to-domain mappings, including both Calc domains. Use shipped catalogs for missing modules.
- Merge XCD values by configuration path, property and English source. Keep the shipped value for ambiguous or missing matches.
- Launch installed LibreOffice directly with process-local resource overrides and an isolated profile. Keep generated data under .preview/<version>/<lang>/ by default. Preserve reusable profile settings across launches and remove temporary sessions on normal exit.
- Keep README.md and --help aligned. Windows was tested with LibreOffice 26.8.3.1. Native Linux support is untested. Verify changes with both fuzzy modes, profile reuse and profile recreation after removal. Distinguish simulated checks from real LibreOffice runs.
