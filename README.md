# StoryBook Studio — Prototype v0.1

A procedural Blender + GitHub Actions proof of concept for a 3D pop-up storybook video.

## What this prototype creates
- A stylized antique book and page block.
- A miniature forest scene rising from the right page.
- A simple procedural fox character.
- Basic character movement and a page animation placeholder.
- A portrait 9:16 H.264 MP4 render.
- A `.blend` file alongside the video.

## Run locally
```bash
blender --background --python main.py -- --output output/storybook.mp4
```

## Run on GitHub
1. Create a GitHub repository.
2. Upload the contents of this folder to the repository root.
3. Open **Actions**.
4. Select **StoryBook Studio - Render Prototype**.
5. Choose `preview` and run the workflow.
6. Download the `storybook-studio-prototype` artifact from the completed run.

## Notes
- This is a visual proof of concept, not the final production engine.
- The fox is procedural placeholder geometry, not a production rigged character.
- The page turn is an initial motion test; a later version will use a proper deforming page mesh and a spine-edge hinge.
- GitHub-hosted runners generally render on CPU. Start with preview quality.
- Blender package versions available through Ubuntu repositories can change. If a workflow fails due to Blender version differences, pin a known Blender release in the workflow.

## Next development steps
1. Replace the page placeholder with a subdivided mesh and controlled curl.
2. Add a real pop-up folding mechanism for trees and scenery.
3. Import rigged GLB characters and animation clips.
4. Add scene JSON parsing and dialogue/audio timing.
5. Add a final assembly stage and render-quality controls.
