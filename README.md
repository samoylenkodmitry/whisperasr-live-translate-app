# WhisperASR Live Translate

A small macOS companion app for [WhisperASR](https://github.com/plateaukao/whisperASR) that watches the live recording window, OCRs visible transcript text, prints English lines as-is, and translates newly visible Chinese lines to English using an OpenAI-compatible Chat Completions API.

This is a workaround for cases where WhisperASR translation works from recorded history but not reliably in the currently recording session.

WhisperASR is developed at [plateaukao/whisperASR](https://github.com/plateaukao/whisperASR).

## Requirements

- macOS with Swift and the Vision framework available.
- WhisperASR running with the live `Recording` window visible.
- WhisperASR translation settings configured, or `OPENAI_API_KEY` set.

The app reads these WhisperASR preferences by default:

- `translationAPIKey`
- `translationEndpoint`
- `translationModel`
- `targetLanguage`

If `translationEndpoint` is empty, it uses `https://api.openai.com/v1`.
If `translationModel` is empty, it uses `gpt-4o-mini`.

## Build

```bash
scripts/package_app.sh
```

The packaged app and release zip will be written to `dist/`.

## Run From Source

```bash
app-resources/watch_translate.py --interval 2 --copy
```

## Release

Create and push a tag:

```bash
git tag v0.1.0
git push origin v0.1.0
```

GitHub Actions will build the `.app`, zip it, and attach it to a GitHub release.
