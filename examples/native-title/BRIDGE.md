# AkiLang title-card bridge (experimental)

This is an offline integration demo, not a new AkiLang backend or a video encoder. It uses the existing Tape CLI to produce the title and the Stage CLI to produce a local, deterministic scene archive. The host reads only the expected small ZIP members in memory and reduces tied cues by keeping the last declaration. The host resolves each scene ID to RGB and sends that RGB and the Tape title to a separate native worker. That worker uses an explicitly selected local font. Neither font nor executable paths can be set by the AkiLang source.

## Reproduce

Use a clean AkiLang checkout at `fc4f924702b05b0d6ebc6750486f10ba241ee2e7`. Create a separate worktree if the demo is on a Draft branch:

```sh
git worktree add --detach ../akilang-cli-checkout fc4f924702b05b0d6ebc6750486f10ba241ee2e7
```

Build the local worker from the [native instructions](README.md). From the demo repository root, pass the executable and your installed font explicitly, with the supplied quote-only fixtures:

```sh
python3 examples/native-title/bridge.py \
  --repo ../akilang-cli-checkout \
  --tape examples/native-title/akira-mv-tape.aki --stage examples/native-title/akira-mv-stage.aki \
  --worker examples/native-title/aki-title-render --font /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf \
  --out-parent . --verify-clean
```

The bridge prints a newly allocated output directory containing exactly three 960×540 RGB PPMs and a JSON manifest. The baseline A/B/A timeline references two native images, at 0, 250 and 500 ms. The edited timeline keeps the same timing and changes just the rendered A asset; the quote fixture compares A to an unselected R record, so the temporary edited source updates that comparison record to keep the condition true. B's image is reused. The default rendering paths make two native calls for the baseline and one for the edit; `--verify-clean` performs two further cold calls to compare exact output pixels. Reuse is process-local, with the executable and font fixed by the operator.

A call counter is not a speed benchmark. The demo does not prove encoding support, persistent cache performance, or determinism across different fonts, OSes, or renderer builds.
