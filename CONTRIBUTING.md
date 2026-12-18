# Contributing to Ready to Post

Bug fixes, clearer wording, updated platform rules, and reproducible test cases are welcome. Keep changes focused: Ready to Post checks a local file and explains the result. It does not upload content or predict approval on a platform.

## Report a bug

Search existing issues first. Describe what you expected and what happened, with the app version, operating system, FFmpeg version, and steps to reproduce. The bundled [synthetic clip](exemplos/exemplo-vertical-45s.mp4) is a good starting point. If the bug needs another example, use a small synthetic or openly shareable clip, and share only what is necessary.

Issues and pull requests are public. Do not post private videos, clips you lack permission to share, credentials, account details, or logs and screenshots containing personal information. Do not disclose suspected security vulnerabilities in public issues or pull requests.

## Propose a change

1. Follow the [setup instructions](README.md#run-on-linux-mint). Open the app with `python -m tanoformato.app` from the prepared virtual environment.
2. Keep each pull request to one change. Add or update tests when behavior changes, including boundaries for duration or aspect ratio when relevant.
3. For a platform rule change, link the current official source and record when you checked it. Keep format compatibility, publishing recommendations, and monetization eligibility separate.
4. If you change user-facing text, update the English and Brazilian Portuguese versions together. Check both languages in the app.
5. Run the tests and describe what you verified in the pull request, including any tests you could not run.

Run the test suite from the project folder after installing the dependencies:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

The tests use FFmpeg and include headless Qt checks. They do not publish videos or sign in to any platform.
