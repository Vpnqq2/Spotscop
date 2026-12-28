name: Build 3D assets

on:
  workflow_dispatch:
  push:
    paths:
      - tools/build_assets.py
      - .github/workflows/build-assets.yml

jobs:
  build:
    runs-on: ubuntu-24.04
    timeout-minutes: 45
    env:
      BLENDER: blender-4.2.3-linux-x64
    steps:
      - uses: actions/checkout@v4

      - name: System libraries
        run: |
          sudo apt-get update
          sudo apt-get install -y xvfb libgl1-mesa-dri libegl1 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6

      - name: Cache Blender
        id: cache
        uses: actions/cache@v4
        with:
          path: ${{ env.BLENDER }}
          key: ${{ env.BLENDER }}

      - name: Download Blender
        if: steps.cache.outputs.cache-hit != 'true'
        run: |
          curl -fL --retry 3 -o blender.tar.xz https://download.blender.org/release/Blender4.2/$BLENDER.tar.xz
          tar -xf blender.tar.xz

      - name: Export GLB assets
        run: ./$BLENDER/blender -b --python-exit-code 1 -P tools/build_assets.py -- --no-render

      - name: Render preview (Eevee)
        id: eevee
        continue-on-error: true
        timeout-minutes: 15
        run: xvfb-run -a ./$BLENDER/blender -b --python-exit-code 1 -P tools/build_assets.py -- --render-only

      - name: Render preview (Cycles fallback)
        if: steps.eevee.outcome == 'failure'
        continue-on-error: true
        timeout-minutes: 20
        run: ./$BLENDER/blender -b --python-exit-code 1 -P tools/build_assets.py -- --render-only --engine CYCLES

      - name: Upload assets
        uses: actions/upload-artifact@v4
        with:
          name: penguin-slide-assets
          path: |
            assets/kit/
            preview/
          if-no-files-found: error
