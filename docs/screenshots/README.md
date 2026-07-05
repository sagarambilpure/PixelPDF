# Screenshots & GIFs

Drop images/GIFs here and reference them from the main `README.md`.

Suggested captures (the README already has a commented-out slot for the first):

| File | Shows |
|------|-------|
| `editor.png` | The main editor: PDF list, page grid, preview |
| `objects.png` | The Objects manager with an item highlighted |
| `recovery.gif` | The password-recovery live thread grid in action |
| `compress.png` | Compress dialog with the before/after preview |

### How to capture a GIF (Windows)

- **Xbox Game Bar**: `Win + G` → record, then convert the MP4 to GIF with any
  online converter or `ffmpeg`:
  ```
  ffmpeg -i clip.mp4 -vf "fps=12,scale=820:-1:flags=lanczos" recovery.gif
  ```
- Or use **ScreenToGif** (free): https://www.screentogif.com

### Wiring an image into the README

Uncomment/adjust the block near the top of `README.md`:

```html
<p align="center"><img src="docs/screenshots/editor.png" width="820"></p>
```
