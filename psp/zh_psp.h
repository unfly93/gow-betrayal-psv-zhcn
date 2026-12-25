#pragma once
#include "engine.h"

namespace gow {
bool pspHasChineseGlyph(char16_t c);
Sprite* zhDrawnGlyph(char16_t c, const Sprite* exemplar);
}  // namespace gow
