# Optional native AkiLang title-card renderer

The independent CLI loads a host-selected TTF/OTF via Blend2D, renders a
background gradient, a translucent band and centered glyphs with a drop shadow
(the text itself is shaped/rasterized by Blend2D), then writes one
960×540 8-bit RGB PPM to stdout. The title accepts 1–24 ASCII uppercase
letters; the color accepts exactly six RGB hex digits. Invalid inputs
emit no image. Tape and Stage do not acquire native dependencies.

Build for Linux against unmodified upstream [Blend2D revision
58ca9460](https://github.com/blend2d/blend2d/tree/58ca9460b4138af6e793184682e9324e0a8053b2)
(C++20; tested with CMake 3.31.6). The test build disables JIT and does not link
AsmJit. If redistributing Blend2D sources, preserve the upstream license notice.

```sh
git init blend2d
git -C blend2d fetch --depth=1 https://github.com/blend2d/blend2d.git 58ca9460b4138af6e793184682e9324e0a8053b2
git -C blend2d checkout --detach FETCH_HEAD
cmake -S blend2d -B build -DCMAKE_BUILD_TYPE=Release -DBLEND2D_STATIC=ON -DBLEND2D_NO_JIT=ON -DBLEND2D_NO_INSTALL=ON -DBLEND2D_TEST=OFF
cmake --build build --parallel
g++ -std=c++20 -O2 -DBL_STATIC -Iblend2d render.cpp build/libblend2d.a -pthread -lm -o aki-title-render
FONT=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
./aki-title-render "$FONT" F22450 AKIRA > card.ppm
python3 verify.py ./aki-title-render "$FONT"
```

The font is not bundled. The tested DejaVu Sans Bold file has SHA-256
`a4c5bc453ca281d90ea079e596da7ae0dfeb5777497c29ec254e76d97ff6f890`.
The output prefix is exactly `P6\n960 540\n255\n`, followed by 1,555,200 RGB
bytes. Determinism is verified for repeated invocations with the pinned
renderer/build and font, not asserted across architectures/font versions.
This is a single-image renderer, not a video encoder or speed benchmark.
