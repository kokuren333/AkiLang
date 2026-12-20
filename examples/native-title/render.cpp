#include <blend2d/blend2d.h>

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string_view>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

namespace {
constexpr int width = 960;
constexpr int height = 540;

int fail(const char* message) {
  std::fprintf(stderr, "aki-title-render: %s\n", message);
  return 1;
}

int hex_digit(char ch) {
  if (ch >= '0' && ch <= '9') return ch - '0';
  if (ch >= 'A' && ch <= 'F') return ch - 'A' + 10;
  if (ch >= 'a' && ch <= 'f') return ch - 'a' + 10;
  return -1;
}
} // namespace

int main(int argc, char** argv) {
  if (argc != 4) return fail("usage: aki-title-render FONT RRGGBB TITLE");
  const std::string_view color(argv[2]), title(argv[3]);
  if (color.size() != 6 || title.empty() || title.size() > 24)
    return fail("expected six hex color digits and 1–24 uppercase ASCII letters");

  std::uint32_t rgb = 0;
  for (char ch : color) {
    const int digit = hex_digit(ch);
    if (digit < 0) return fail("invalid RGB hex digit");
    rgb = (rgb << 4u) | static_cast<std::uint32_t>(digit);
  }
  for (const char ch : title)
    if (ch < 'A' || ch > 'Z') return fail("title must be uppercase ASCII letters");

  BLFontFace face;
  BLFont font;
  BLGlyphBuffer glyphs;
  BLPath outline;
  BLBox bounds{};
  if (face.create_from_file(argv[1]) != BL_SUCCESS) return fail("cannot load font");
  const auto shape_title = [&](float size) {
    return font.create_from_face(face, size) == BL_SUCCESS &&
           glyphs.set_utf8_text(title.data(), title.size()) == BL_SUCCESS &&
           font.shape(glyphs) == BL_SUCCESS && !glyphs.has_undefined_chars() &&
           outline.clear() == BL_SUCCESS &&
           font.get_glyph_run_outlines(glyphs.glyph_run(), outline) == BL_SUCCESS &&
           outline.get_bounding_box(&bounds) == BL_SUCCESS &&
           bounds.x1 > bounds.x0 && bounds.y1 > bounds.y0;
  };
  if (!shape_title(160.0f)) return fail("cannot shape visible title glyphs");
  const double ink_width = bounds.x1 - bounds.x0;
  const double ink_height = bounds.y1 - bounds.y0;
  if ((ink_width > 820.0 || ink_height > 240.0) &&
      !shape_title(static_cast<float>(160.0 * std::min(820.0 / ink_width, 240.0 / ink_height))))
    return fail("cannot fit title");

  BLImage image;
  BLContext ctx;
  BLGradient backdrop;
  const BLPoint origin(width / 2.0 - (bounds.x0 + bounds.x1) / 2.0,
                       height / 2.0 - (bounds.y0 + bounds.y1) / 2.0);
  if (image.create(width, height, BL_FORMAT_XRGB32) != BL_SUCCESS ||
      ctx.begin(image) != BL_SUCCESS ||
      backdrop.create(BLLinearGradientValues(0, 0, width, height)) != BL_SUCCESS ||
      backdrop.add_stop(0.0, BLRgba32(0xff000000u | rgb)) != BL_SUCCESS ||
      backdrop.add_stop(1.0, BLRgba32(0xff0c1020u)) != BL_SUCCESS ||
      ctx.fill_all(backdrop) != BL_SUCCESS ||
      ctx.fill_rect(0, 118, width, 304, BLRgba32(0x78080c16u)) != BL_SUCCESS ||
      ctx.fill_rect(0, 118, width, 2, BLRgba32(0x66ffffffu)) != BL_SUCCESS ||
      ctx.fill_rect(0, 420, width, 2, BLRgba32(0x66ffffffu)) != BL_SUCCESS ||
      ctx.fill_path(BLPoint(origin.x + 4, origin.y + 6), outline,
                         BLRgba32(0xa0000000u)) != BL_SUCCESS ||
      ctx.fill_path(origin, outline, BLRgba32(0xfff4f7ffu)) != BL_SUCCESS ||
      ctx.end() != BL_SUCCESS)
    return fail("Blend2D rendering failed");

  BLImageData data{};
  if (image.get_data(&data) != BL_SUCCESS) return fail("cannot access raster pixels");
#ifdef _WIN32
  if (_setmode(_fileno(stdout), _O_BINARY) == -1) return fail("cannot set stdout to binary mode");
#endif
  if (std::fputs("P6\n960 540\n255\n", stdout) == EOF) return fail("cannot write PPM header");
  std::array<unsigned char, width * 3> row{};
  for (int y = 0; y < height; ++y) {
    const auto* source = static_cast<const unsigned char*>(data.pixel_data) + y * data.stride;
    for (int x = 0; x < width; ++x) {
      std::uint32_t pixel;
      std::memcpy(&pixel, source + x * sizeof pixel, sizeof pixel);
      row[3 * x] = static_cast<unsigned char>(pixel >> 16u);
      row[3 * x + 1] = static_cast<unsigned char>(pixel >> 8u);
      row[3 * x + 2] = static_cast<unsigned char>(pixel);
    }
    if (std::fwrite(row.data(), 1, row.size(), stdout) != row.size()) return fail("cannot write raster");
  }
  return std::fflush(stdout) == 0 ? 0 : fail("cannot flush image");
}
