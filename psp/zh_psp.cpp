#include "zh_psp.h"

#include <algorithm>
#include <array>
#include <map>
#include <string>
#include <utility>

namespace gow {
namespace {
#include "zh_glyphs_16.inc"

struct ZhGlyph {
  Image image;
  Sprite sprite{&image};
};

// Map nodes never move: every Sprite's Image pointer stays valid.
std::map<std::pair<uint64_t, uint32_t>, ZhGlyph> zhGlyphs;

uint32_t rowInk(const Sprite& source, int y) {
  int best = -1;
  uint32_t color = nativeColor(0xffed6800u);
  const auto& im = *source.sheet;
  if (source.srcY + y < 0 || source.srcY + y >= im.h) return color;
  for (int x = std::max<int>(0, source.srcX); x < std::min<int>(im.w, source.srcX + source.width); ++x) {
    uint32_t c = im.px[(source.srcY + y) * im.pitch() + x];
    const int strength = int(c >> 24) * 1024 + (c & 255) + ((c >> 8) & 255) + ((c >> 16) & 255);
    if ((c >> 24) > 96 && strength > best) {
      best = strength;
      color = c | 0xff000000u;
    }
  }
  return color;
}

uint64_t fontInkSignature(const Sprite& exemplar) {
  const int exH = std::max(1, (int)exemplar.height);
  uint64_t h = 14695981039346656037ull;
  for (int y = 0; y < 16; ++y) {
    const int sampleY = std::clamp(y * exH / 16, 0, exH - 1);
    const uint32_t ink = rowInk(exemplar, sampleY);
    h ^= (uint64_t)ink;
    h *= 1099511628211ull;
  }
  return h ? h : 1ull;
}

Sprite* drawPsButton(char16_t c) {
  static constexpr const char* kCap[15] = {
    ".....OOOOO.....",
    "...OOHHHHHOO...",
    "..OHHBBBBBHHO..",
    ".OHBBBBBBBBBHO.",
    ".OBBBBBBBBBBBO.",
    "OOBBBBBBBBBBBOO",
    "OBBBBBBBBBBBBBO",
    "OBBBBBBBBBBBBBO",
    "OBBBBBBBBBBBBBO",
    "OOBBBBBBBBBBBOO",
    ".OSSSSSSSSSSSO.",
    ".OSSSSSSSSSSSO.",
    "..OSSSSSSSSSO..",
    "...OOSSSSSOO...",
    ".....OOOOO.....",
  };
  static constexpr const char* kCross[15] = {
    "...............",
    "...............",
    "...............",
    "...............",
    "....CD...DC....",
    "....DCD.DCD....",
    ".....DCDCD.....",
    "......DCD......",
    ".....DCDCD.....",
    "....DCD.DCD....",
    "....CD...DC....",
    "...............",
    "...............",
    "...............",
    "...............",
  };
  static constexpr const char* kCircle[15] = {
    "...............",
    "...............",
    "...............",
    "...............",
    ".....DCCCD.....",
    "....DC...CD....",
    "....C.....C....",
    "....C.....C....",
    "....C.....C....",
    "....DC...CD....",
    ".....DCCCD.....",
    "...............",
    "...............",
    "...............",
    "...............",
  };
  static constexpr const char* kSquare[15] = {
    "...............",
    "...............",
    "...............",
    "...............",
    "....CCCCCCC....",
    "....C.....C....",
    "....C.....C....",
    "....C.....C....",
    "....C.....C....",
    "....C.....C....",
    "....CCCCCCC....",
    "...............",
    "...............",
    "...............",
    "...............",
  };
  static constexpr const char* kTriangle[15] = {
    "...............",
    "...............",
    "...............",
    ".......C.......",
    "......DCD......",
    "......C.C......",
    ".....DC.CD.....",
    ".....C...C.....",
    "....DC...CD....",
    "....C.....C....",
    "....CCCCCCC....",
    "...............",
    "...............",
    "...............",
    "...............",
  };

  // PSP 肩键 L / R (19x15) 与 START / SELECT 胶囊键
  if (c >= 0xE001 && c <= 0xE004) {
    auto [it, fresh] = zhGlyphs.try_emplace({0ull, (32u << 16) | uint32_t(c)});
    auto& g = it->second;
    if (!fresh) return &g.sprite;

    const char* label = (c == 0xE001) ? "L" : (c == 0xE002) ? "R" : (c == 0xE003) ? "START" : "SELECT";
    const int nch = (int)std::char_traits<char>::length(label);
    const bool shoulder = (c == 0xE001 || c == 0xE002);
    const int w = shoulder ? 19 : (nch * 4 + 9);
    const int h = 15;
    g.image.w = w;
    g.image.h = h;
    g.image.px.assign((size_t)(w * h), 0);

    const uint32_t colO = nativeColor(0xff101014u);
    const uint32_t colH = nativeColor(0xff787886u);
    const uint32_t colB = nativeColor(0xff2e2e38u);
    const uint32_t colS = nativeColor(0xff1e1e26u);
    const uint32_t colT = nativeColor(0xfff0f0f5u);

    auto inside = [&](int x, int y) -> bool {
      if (y < 2 || y > 12 || x < 0 || x >= w) return false;
      if (shoulder) {
        if (c == 0xE001 && y <= 4 && x < (5 - y)) return false;
        if (c == 0xE002 && y <= 4 && x >= w - (5 - y)) return false;
        if (y == 2 && (x == 0 || x == w - 1)) return false;
        if (y == 12 && (x == 0 || x == w - 1)) return false;
        return true;
      }
      int r = (y == 2 || y == 12) ? 3 : (y == 3 || y == 11) ? 1 : 0;
      return x >= r && x < w - r;
    };

    for (int y = 0; y < h; ++y) {
      for (int x = 0; x < w; ++x) {
        if (inside(x, y)) {
          bool border = !inside(x - 1, y) || !inside(x + 1, y) || !inside(x, y - 1) || !inside(x, y + 1);
          g.image.px[(size_t)(y * w + x)] = border ? colO : (y <= 4 ? colH : (y >= 10 ? colS : colB));
        }
      }
    }

    auto glyph3x5 = [](char ch) -> std::array<uint8_t, 5> {
      switch (ch) {
        case 'L': return {4, 4, 4, 4, 7};
        case 'R': return {6, 5, 6, 5, 5};
        case 'S': return {3, 4, 2, 1, 6};
        case 'T': return {7, 2, 2, 2, 2};
        case 'A': return {2, 5, 7, 5, 5};
        case 'E': return {7, 4, 6, 4, 7};
        case 'C': return {3, 4, 4, 4, 3};
        default:  return {0, 0, 0, 0, 0};
      }
    };

    const int textW = nch * 4 - 1;
    const int sx = (w - textW) / 2;
    const int sy = 5;
    for (int i = 0; i < nch; ++i) {
      auto rows = glyph3x5(label[i]);
      for (int ry = 0; ry < 5; ++ry) {
        for (int rx = 0; rx < 3; ++rx) {
          if (rows[ry] & (1 << (2 - rx))) {
            g.image.px[(size_t)((sy + ry) * w + (sx + i * 4 + rx))] = colT;
          }
        }
      }
    }
    g.sprite.width = w;
    g.sprite.height = h;
    g.sprite.offsetY = 1;
    g.sprite.advance = w + 2;
    return &g.sprite;
  }

  // PSP 十字方向键: { 上, } 下, [ 左, ] 右 (15x15)
  if (c == u'{' || c == u'}' || c == u'[' || c == u']') {
    auto [it, fresh] = zhGlyphs.try_emplace({0ull, (32u << 16) | uint32_t(c)});
    auto& g = it->second;
    if (!fresh) return &g.sprite;

    g.image.w = 15;
    g.image.h = 15;
    g.image.px.assign(15 * 15, 0);

    const uint32_t colO = nativeColor(0xff101014u);
    const uint32_t colB = nativeColor(0xff2c2c36u);
    const uint32_t colS = nativeColor(0xff1e1e26u);
    const uint32_t colHi = nativeColor(0xffff9628u);
    const uint32_t colHd = nativeColor(0xffcc5810u);

    auto inArm = [](int x, int y) -> bool {
      return (x >= 5 && x <= 9 && y >= 1 && y <= 13) || (y >= 5 && y <= 9 && x >= 1 && x <= 13);
    };

    for (int y = 0; y < 15; ++y) {
      for (int x = 0; x < 15; ++x) {
        if (!inArm(x, y)) continue;
        bool border = !inArm(x - 1, y) || !inArm(x + 1, y) || !inArm(x, y - 1) || !inArm(x, y + 1);
        uint32_t px = border ? colO : ((x >= 6 && x <= 8 && y >= 6 && y <= 8) ? colS : colB);
        bool active = (c == u'{' && y >= 2 && y <= 5 && x >= 6 && x <= 8) ||
                      (c == u'}' && y >= 9 && y <= 12 && x >= 6 && x <= 8) ||
                      (c == u'[' && x >= 2 && x <= 5 && y >= 6 && y <= 8) ||
                      (c == u']' && x >= 9 && x <= 12 && y >= 6 && y <= 8);
        if (active) {
          bool dark = (c == u'{' && y == 5) || (c == u'}' && y == 12) ||
                      (c == u'[' && x == 5) || (c == u']' && x == 12);
          px = dark ? colHd : colHi;
        }
        g.image.px[(size_t)(y * 15 + x)] = px;
      }
    }
    g.sprite.width = 15;
    g.sprite.height = 15;
    g.sprite.offsetY = 1;
    g.sprite.advance = 17;
    return &g.sprite;
  }

  // PlayStation 功能键 × ○ □ △ (15x15)
  const char* const* sym = nullptr;
  uint32_t colC = 0, colD = 0;
  if (c == u'×')      { sym = kCross;    colC = nativeColor(0xff68bcffu); colD = nativeColor(0xff386894u); }
  else if (c == u'○') { sym = kCircle;   colC = nativeColor(0xffff5e5eu); colD = nativeColor(0xff8e3438u); }
  else if (c == u'□') { sym = kSquare;   colC = nativeColor(0xfff48cc8u); colD = nativeColor(0xff8a4c72u); }
  else if (c == u'△') { sym = kTriangle; colC = nativeColor(0xff48e29au); colD = nativeColor(0xff287c58u); }
  else return nullptr;

  auto [it, fresh] = zhGlyphs.try_emplace({0ull, (32u << 16) | uint32_t(c)});
  auto& g = it->second;
  if (!fresh) return &g.sprite;

  g.image.w = 15;
  g.image.h = 15;
  g.image.px.assign(15 * 15, 0);
  const uint32_t colO = nativeColor(0xff101014u);
  const uint32_t colH = nativeColor(0xff6c6c78u);
  const uint32_t colB = nativeColor(0xff2a2a33u);
  const uint32_t colS = nativeColor(0xff1d1d24u);

  for (int y = 0; y < 15; ++y) {
    for (int x = 0; x < 15; ++x) {
      uint32_t px = 0;
      switch (kCap[y][x]) {
        case 'O': px = colO; break;
        case 'H': px = colH; break;
        case 'B': px = colB; break;
        case 'S': px = colS; break;
        default: break;
      }
      if (sym[y][x] == 'C') px = colC;
      else if (sym[y][x] == 'D') px = colD;
      g.image.px[(size_t)(y * 15 + x)] = px;
    }
  }
  g.sprite.width = 15;
  g.sprite.height = 15;
  g.sprite.offsetY = 1;
  g.sprite.advance = 17;
  return &g.sprite;
}
}  // namespace

bool pspHasChineseGlyph(char16_t c) {
  if (c == u'\u3000') return true;
  if (c == u'□' || c == u'×' || c == u'○' || c == u'△') return false;
  auto it = std::lower_bound(
      std::begin(kZhGlyphs16), std::end(kZhGlyphs16), c,
      [](const ZhGlyph16& a, char16_t v) { return a.code < v; });
  return it != std::end(kZhGlyphs16) && it->code == c;
}

Sprite* zhDrawnGlyph(char16_t c, const Sprite* exemplar) {
  if (!exemplar || !exemplar->sheet) return nullptr;

  if (c == u'\u3000') {
    auto [it, fresh] = zhGlyphs.try_emplace({0ull, (16u << 16) | uint32_t(c)});
    auto& g = it->second;
    if (!fresh) return &g.sprite;
    g.image.w = 16;
    g.image.h = 16;
    g.image.px.assign(16 * 16, 0);
    g.sprite.width = 16;
    g.sprite.height = 16;
    g.sprite.offsetY = 0;
    g.sprite.advance = 17;
    return &g.sprite;
  }

  if (c == u'□' || c == u'×' || c == u'○' || c == u'△' ||
      c == u'{' || c == u'}' || c == u'[' || c == u']' ||
      (c >= 0xE001 && c <= 0xE004)) {
    return drawPsButton(c);
  }

  auto zh16It = std::lower_bound(
      std::begin(kZhGlyphs16), std::end(kZhGlyphs16), c,
      [](const ZhGlyph16& g, char16_t v) { return g.code < v; });
  if (zh16It == std::end(kZhGlyphs16) || zh16It->code != c) return nullptr;

  auto [it, fresh] = zhGlyphs.try_emplace({fontInkSignature(*exemplar), (16u << 16) | uint32_t(c)});
  auto& g = it->second;
  if (!fresh) return &g.sprite;

  const int w = zh16It->advance;
  const int h = 16;
  g.image.w = w;
  g.image.h = h;
  g.image.px.assign((size_t)(w * h), 0);
  const int exH = std::max(1, (int)exemplar->height);
  for (int y = 0; y < h; ++y) {
    const int sampleY = std::clamp(y * exH / h, 0, exH - 1);
    const uint32_t ink = rowInk(*exemplar, sampleY);
    const uint16_t mask = zh16It->rows[y];
    for (int x = 0; x < w && x < 16; ++x) {
      if (mask & (1u << (15 - x))) g.image.px[(size_t)(y * w + x)] = ink;
    }
  }
  const bool fullPunct =
      (c == u'，' || c == u'。' || c == u'、' || c == u'！' || c == u'？' ||
       c == u'：' || c == u'；' || c == u'（' || c == u'）' || c == u'“' ||
       c == u'”' || c == u'‘' || c == u'’' || c == u'《' || c == u'》');
  g.sprite.width = w;
  g.sprite.height = h;
  g.sprite.offsetY = 0;
  g.sprite.advance = fullPunct ? 17 : (w + 1);
  return &g.sprite;
}
}  // namespace gow
