#!/usr/bin/env python3
"""Apply Chinese UI, layout, boot-flow, and PSP/PSV gameplay patches to psp/GamePsp.cpp."""
import re
import sys
from pathlib import Path


def must_replace(src: str, old: str, new: str, tag: str, count: int = 1) -> str:
    found = src.count(old)
    if count > 0:
        assert found == count, f"补丁锚点命中次数异常 [{tag}]: 期望 {count}, 实际 {found}"
        return src.replace(old, new, count)
    assert found > 0, f"补丁锚点未命中 [{tag}]"
    return src.replace(old, new)


def must_sub(src: str, pat: str, repl: str, tag: str, count: int = 0) -> str:
    out, n = re.subn(pat, repl, src, count=count)
    if count > 0:
        assert n == count, f"正则补丁命中次数异常 [{tag}]: 期望 {count}, 实际 {n}"
    else:
        assert n > 0, f"正则补丁未命中 [{tag}]"
    return out


def patch(path: Path) -> None:
    txt = path.read_text(encoding="utf-8")
    if "String toOrbDigits(" in txt:
        raise RuntimeError(f"{path} 已经打过补丁，请先从干净的 Game.cpp 重新生成后再运行")

    # 1. 辅助函数与双系统状态变量
    helper = """namespace {
String toOrbDigits(const String& s) {
  std::u16string out = s.str();
  for (char16_t& ch : out) {
    if (ch >= u'0' && ch <= u'9') ch = (char16_t)(0xE010 + (ch - u'0'));
  }
  return String(out.c_str());
}
String toZhDigits(const String& s) {
  std::u16string out = s.str();
  for (char16_t& ch : out) {
    if (ch >= u'0' && ch <= u'9') ch = (char16_t)(0xE020 + (ch - u'0'));
  }
  return String(out.c_str());
}
int pspWeaponSlot = 0;      // 0=雅典娜之刃, 1=阿尔忒弥斯之刃
int pspMagicSlot = 2;       // 2=美杜莎之凝视, 3=哈迪斯之军
bool pspHeavyQueued = false;
int pspHeavyPct = 100;      // 重击伤害百分比：裸按70%、□→△ 85%、□→□→△及满段100%
int pspHeavyWindup = 0;     // 地面裸按重攻击前摇计时 (ms)
bool pspDeferSwingSfx = false; // 裸按重击前摇结束再播挥刀音效
bool pspAirHeavyUsed = false;
int pspNoMagicFlash = 0;    // 缺蓝按 R 时的蓝条闪烁计时 (ms)
int pspHudIcon(int mode, int upgSel) {
  int idx = (38 + mode) + ((upgSel > 0) ? (4 - upgSel) : 0);
  if (idx > 41) idx = (38 + (idx - 41)) - 1;
  return idx;
}
}  // namespace

"""
    m_ns = re.search(r"namespace\s+gow\s*\{\r?\n", txt)
    assert m_ns, "未找到 namespace gow"
    txt = txt[:m_ns.end()] + helper + txt[m_ns.end():]

    # 2. 跳过语言选择(78)与音频选择(79)，默认开声直入主菜单(80)
    txt = must_replace(
        txt,
"""      panelText = newArr<String>(3);
      panelText[0] = this->getString(36);
      panelText[1] = String(u"");
      panelText[2] = String(u"");
      this->a(ij, il);
      state = 78;""",
"""      this->loadStringTable(languageStringBanks[languageIndex]);
      this->soundPlayer->setSoundOn(true);
      iQ = true;
      this->playSound(9);
      this->setBarTargets(0, 0, 35, 35);
      this->iN = false;
      this->iG = true;
      this->saveGame(1);
      state = 80;""",
        "2_skip_lang_audio",
    )

    # 3. 过场滚动框高度与对话框高度适配 19px 行高
    txt = must_replace(txt, "this->a(var2, aU, 12, 35, 200, 250, 30);", "this->a(var2, aU, 12, 35, 200, kScreenH - 70, 30);", "3_scroll_intro")
    txt = must_replace(txt, "this->a(this->aP, aU, 12, 35, 200, 250, 30);", "this->a(this->aP, aU, 12, 35, 200, kScreenH - 70, 30);", "3_scroll_story")
    txt = must_replace(
        txt,
        "this->a(this->aP, aU, 12, 0, 200, ((lineHeight * 5) + halfLineHeight), 30);",
        "this->a(this->aP, aU, 12, 0, 200, 84, 30);",
        "3_dialogue_height",
        count=2,
    )

    # 4. 过场介绍空 2 格、游戏内对话空 1 格
    txt = must_replace(
        txt,
"""      } else if ((var11.charAt(0) == ((char16_t)42))) {
        var11 = var11.substring(1, var11.length());
      }
    }""",
"""      } else if ((var11.charAt(0) == ((char16_t)42))) {
        var11 = var11.substring(1, var11.length());
      }
    }
    if (((var4 == 35) || (var4 == 0)) && (!var11.equals(String(u"")))) {
      const char16_t* pad = (var4 == 35) ? u"\\u3000\\u3000" : u"\\u3000";
      std::u16string indented = pad;
      const std::u16string& raw = var11.str();
      for (size_t idx = 0; idx < raw.size(); ++idx) {
        indented.push_back(raw[idx]);
        if (raw[idx] == u'\\n' && idx + 1 < raw.size() && raw[idx + 1] != u'\\n') {
          indented.append(pad);
        }
      }
      var11 = String(indented.c_str());
    }""",
        "4_zh_indent",
    )

    # 5. 中文满宽换行 + 避头点保护
    txt = must_replace(
        txt,
"""      int var21 = 0;
      if (var19) {
        var21 = var16;
      } else if ((var16 == var13)) {
        var21 = (var13 - 1);
      } else if (((var21 = jlang::max<int>((int)(var11.lastIndexOf(32, var16)), (int)(var11.lastIndexOf(46, (var16 - 1))))) == (-1))) {
        var21 = jlang::min<int>((int)((var16 - 1)), (int)((var13 - 1)));
      } else if ((var21 < var15)) {
        var21 = (var16 - 1);
      }""",
"""      int var21 = 0;
      if (var19) {
        var21 = var16;
      } else if ((var16 == var13)) {
        var21 = (var13 - 1);
      } else {
        int fitEnd = std::max(var15, var16 - 2);
        if (var11.charAt(fitEnd) >= 0x80) {
          var21 = fitEnd;
          if (fitEnd + 1 < var13 && fitEnd > var15) {
            char16_t nxt = var11.charAt(fitEnd + 1);
            if (nxt == u'！' || nxt == u'。' || nxt == u'，' || nxt == u'、' ||
                nxt == u'？' || nxt == u'：' || nxt == u'；' || nxt == u'”' ||
                nxt == u'’' || nxt == u'）' || nxt == u'!' || nxt == u'.' ||
                nxt == u',' || nxt == u'?' || nxt == u':' || nxt == u';') {
              var21 = fitEnd - 1;
            }
          }
        } else {
          var21 = jlang::max<int>((int)(var11.lastIndexOf(32, fitEnd + 1)), (int)(var11.lastIndexOf(46, fitEnd)));
          if (var21 < var15) var21 = fitEnd;
        }
      }""",
        "5_zh_wrap",
    )

    # 6. 对话框左侧武器图标精确居中（同时消除 var19/var20 未使用警告）
    txt = must_replace(
        txt,
        "aK[var15]->draw(var1, (((19 - uiX()) - aK[var15]->offsetX) + var19), ((19 - aK[var15]->offsetY) + var20), 0);",
        "(void)var19; (void)var20;\n      aK[var15]->draw(var1, ((hW + (this->ct[this->cv]->width >> 3)) + ((aK[89]->width - aK[var15]->width) >> 1) - aK[var15]->offsetX), ((hX + lineHeight) + ((aK[89]->height - aK[var15]->height) >> 1) - aK[var15]->offsetY), 0);",
        "6_dialogue_icon",
    )

    # 7. HUD 红魂数字使用原版数字并上移至 y=32
    txt = must_replace(
        txt,
        "this->drawString(var1, String::valueOf(this->upgradePoints), 79, 33, 1);",
        "this->drawString(var1, toOrbDigits(String::valueOf(this->upgradePoints)), 79, 32, 1);",
        "7_hud_orbs",
    )

    # 8. 底栏加高到 32px（战斗态不画底栏），文字居中在 kScreenH - 23，软键内收 24px
    txt = must_replace(txt, "this->setClip(var1, (-uiX()), 0, viewW, kScreenH - 14);", "this->setClip(var1, (-uiX()), 0, viewW, kScreenH);", "8_clip_full", count=0)
    txt = must_replace(
        txt,
"""  var1->fillRect((-uiX()), (kScreenH - 14), viewW, 14);
  var1->setColor(9787452);
  var1->drawLine((-uiX()), (kScreenH - 14), (240 + uiX()), (kScreenH - 14));
  var1->setColor(4269078);
  var1->drawLine((-uiX()), (kScreenH - 13), (240 + uiX()), (kScreenH - 13));""",
"""  if (state != 100) {
    var1->fillRect((-uiX()), (kScreenH - 32), viewW, 32);
    var1->setColor(9787452);
    var1->drawLine((-uiX()), (kScreenH - 32), (240 + uiX()), (kScreenH - 32));
    var1->setColor(4269078);
    var1->drawLine((-uiX()), (kScreenH - 30), (240 + uiX()), (kScreenH - 30));
  }""",
        "8_bottom_bar",
    )
    txt = must_replace(txt, "(((kScreenH - 14) + halfLineHeight) - 6)", "(kScreenH - 23)", "8_bottom_text_y", count=0)
    txt = must_replace(txt, "(kScreenH - 13)", "(kScreenH - 30)", "8_bottom_lines_y", count=0)
    txt = must_replace(txt, "(this->stringWidth(var5) + 3) : (-3)", "(this->stringWidth(var5) + 24) : (-24)", "8_softkey_pad")

    # 9. 主菜单：「背叛」移到 Logo 后绘制，固定 20px 行距，箭头居中
    txt = must_replace(
        txt,
"""  this->setFont(this->titleFont);
  this->drawString(var1, this->getString(274), halfWidth, (this->menuSprites[0]->height + this->menuSprites[1]->height), 1);
  this->setFont(this->menuFont);""",
        "  this->setFont(this->menuFont);",
        "9_menu_title_strip",
    )
    txt = must_replace(
        txt,
"""  if (this->aj) {
    this->aj = false;
  }""",
"""  if (this->aj) {
    this->aj = false;
  }
  this->setClip(var1, (-uiX()), 0, viewW, kScreenH);
  this->setFont(this->titleFont);
  this->drawString(var1, this->getString(274), halfWidth, (this->menuSprites[0]->height + this->menuSprites[1]->height) + 2, 1);
  this->setFont(this->menuFont);""",
        "9_menu_title_insert",
    )
    txt = must_replace(txt, "this->iK = ((this->iK + lineHeight) + (lineHeight >> 2));", "this->iK += 20;", "9_menu_spacing")
    txt = must_sub(
        txt,
        r"bq\[2\]->draw\(var1, halfWidth - offset - bq\[2\]->width, [^,]+, 0\);",
        "bq[2]->draw(var1, halfWidth - offset - bq[2]->width, (this->iK + 8 - (bq[2]->height >> 1) - bq[2]->offsetY), 0);",
        "9_arrow_left",
        count=1,
    )
    txt = must_sub(
        txt,
        r"bq\[3\]->draw\(var1, halfWidth \+ offset, [^,]+, 0\);",
        "bq[3]->draw(var1, halfWidth + offset, (this->iK + 8 - (bq[3]->height >> 1) - bq[3]->offsetY), 0);",
        "9_arrow_right",
        count=1,
    )

    # 10. 强化界面靠左全屏铺满 + 右侧居中 + 原版红魂数字
    txt = must_replace(
        txt,
        "Engine::drawRgbAlias(var1, firePixels, 0, this->fireWidth(), (var2 ? (var3 - uiX()) : var3), var4, (var2 ? (viewW - ((this->iy - (this->iy >> 2)) + 1)) : jlang::min<int>((int)((240 - ((this->iy - (this->iy >> 2)) + 1))), (int)((240 - var3)))), 140, false);",
        "Engine::drawRgbAlias(var1, firePixels, 0, this->fireWidth(), (var2 ? (var3 - uiX()) : var3), var4, (var2 ? (viewW - ((this->iy - (this->iy >> 2)) + 1)) : jlang::min<int>((int)(this->fireWidth()), (int)(viewW - var3))), 140, false);",
        "10_upgrade_fire",
    )
    start_sig = "void Game::drawUpgradeScreen(Surface* var1) {"
    end_sig = "\nvoid Game::drawHud(Surface* var1) {"
    s_idx = txt.index(start_sig)
    e_idx = txt.index(end_sig, s_idx)
    new_upgrade = """void Game::drawUpgradeScreen(Surface* var1) {
  this->bp = 0;
  var1->translate((-uiX()), 0);
  var1->setColor(0);
  var1->fillRect(0, 0, viewW, kScreenH);
  this->setFont(this->mainFont);
  this->drawFireEffect(var1, false);
  this->drawFrame(var1, aK, 134, 5, (this->bm + this->bp), 0);
  this->drawFrame(var1, aK, 133, 0, this->bp, 0);
  bn = (jstr(String(u"~ ")) + jstr(toOrbDigits(String::valueOf(this->upgradePoints))));
  this->drawString(var1, bn, 13, 4, 4);
  bn = this->getString((116 + upgradeSelection));
  const int rightCenter = (95 + viewW) >> 1;
  bq[0]->draw(var1, rightCenter, (28 - bq[0]->height), 0);
  if ((bn.indexOf(10) != (-1))) {
    this->drawString(var1, bn.substring(0, bn.indexOf(10)), rightCenter, 34, 1);
    this->drawString(var1, bn.substring((bn.indexOf(10) + 1), bn.length()), rightCenter, (34 + lineHeight + 2), 1);
  } else {
    this->drawString(var1, this->getString((116 + upgradeSelection)), rightCenter, 40, 1);
  }
  int var2 = 0;
  if ((upgradeSelection == 0)) {
    this->bo = bladesLevel;
    if ((bladesLevel <= 3)) {
      var2 = (bladesCosts[this->bo] - this->upgradeProgressA);
    }
  } else if ((upgradeSelection == 1)) {
    this->bo = magicALevel;
    if ((magicALevel <= 3)) {
      var2 = (magicACosts[this->bo] - this->upgradeProgressB);
    }
  } else if ((upgradeSelection == 3)) {
    this->bo = magicCLevel;
    if ((magicCLevel <= 3)) {
      var2 = (magicCCosts[this->bo] - this->upgradeProgressD);
    }
  } else {
    this->bo = magicBLevel;
    if ((magicBLevel <= 3)) {
      var2 = (magicBCosts[this->bo] - this->upgradeProgressC);
    }
  }
  if ((this->bo <= 3)) {
    this->drawString(var1, (jstr(this->getString(223)) + jstr(String::valueOf((this->bo + 1)))), rightCenter, 84, 1);
    this->drawString(var1, (jstr(toOrbDigits(String::valueOf(var2))) + jstr(String(u" ~"))), rightCenter, 142, 1);
    this->drawString(var1, this->getString(224), rightCenter, 170, 1);
    this->drawString(var1, this->getString(225), rightCenter, 196, 1);
  } else {
    this->drawString(var1, this->getString(241), rightCenter, 84, 1);
  }
  bq[1]->draw(var1, rightCenter, 114, 0);
  if ((this->bk > 0)) {
    const int popX = (viewW >> 1) - (halfWidth >> 1);
    const int popCenter = viewW >> 1;
    var1->setColor(855564);
    var1->fillRect(popX, (halfHeight - (halfHeight >> 2)), halfWidth, ((halfHeight >> 1) + lineHeight));
    var1->setColor(4269080);
    var1->drawRect((popX - 1), ((halfHeight - (halfHeight >> 2)) - 1), (halfWidth + 1), (((halfHeight >> 1) + 1) + lineHeight));
    var1->setColor(5911589);
    var1->drawRect((popX - 2), ((halfHeight - (halfHeight >> 2)) - 2), (halfWidth + 3), (((halfHeight >> 1) + 3) + lineHeight));
    if ((bn.indexOf(10) != (-1))) {
      this->drawString(var1, bn.substring(0, bn.indexOf(10)), popCenter, ((halfHeight - lineHeight) - (lineHeight >> 1)), 1);
      this->drawString(var1, bn.substring((bn.indexOf(10) + 1), bn.length()), popCenter, (halfHeight - (lineHeight >> 1)), 1);
    } else {
      this->drawString(var1, this->getString((116 + upgradeSelection)), popCenter, (halfHeight - (halfHeight >> 2)), 1);
    }
    this->drawString(var1, this->getString(222), popCenter, (halfHeight + lineHeight), 1);
  }
  var1->translate(uiX(), 0);
}
"""
    txt = txt[:s_idx] + new_upgrade + txt[e_idx:]

    # 12. 底栏不再显示菜单 (197)
    txt = must_sub(txt, r'(drawBottomBar\([^,]+,\s*[^,]+,\s*)(?:197|\(197\))(\s*\);)', r'\1(-1)\2', "12_hide_menu_softkey")

    # 13. 正常游玩 (case 100) 不画底栏与软键，每帧仅浮空绘制献祭门/连击/竞技场计数
    txt = must_sub(
        txt,
        r'case 100:\s*\n\s*if \(this->iF\) \{\s*\n\s*this->drawBottomBar\([^;]+\);\s*\n\s*return;\s*\n\s*\}(?:\s*\n\s*return;)?',
        'case 100:\n          this->drawBottomBar(var1, (-1), (-1));\n          return;',
        "13_gameplay_floating_bar",
        count=1,
    )

    # 14. 底栏浮空数字风格统一（连击数、献祭门剩余数、竞技场击杀数均用 16px 点阵数字）
    txt = must_replace(
        txt,
        'this->drawString(var1, (jstr((jstr(comboHits) + jstr(String(u" ")))) + jstr(this->getString(171))), 120, (kScreenH - 23), 1);',
        'this->drawString(var1, (jstr((jstr(toZhDigits(String::valueOf(comboHits))) + jstr(String(u" ")))) + jstr(this->getString(171))), 120, (kScreenH - 23), 1);',
        "14_combo_digits",
    )
    txt = must_replace(
        txt,
        'String var4 = (jstr((jstr((this->arenaKillsNeeded[this->activeArena] - arenaKills[this->activeArena])) + jstr(String(u" ")))) + jstr(this->getString(195)));',
        'String var4 = (jstr((jstr(toZhDigits(String::valueOf((this->arenaKillsNeeded[this->activeArena] - arenaKills[this->activeArena])))) + jstr(String(u" ")))) + jstr(this->getString(195)));',
        "14_arena_digits",
    )
    txt = must_replace(
        txt,
        "this->drawString(var1, (jstr(this->getString(246)) + jstr(this->killCount)), 120, (kScreenH - 23), 1);",
        "this->drawString(var1, (jstr(this->getString(246)) + jstr(toZhDigits(String::valueOf(this->killCount)))), 120, (kScreenH - 23), 1);",
        "14_challenge_digits",
    )

    # 15. PSP/PSV 风格完整改造：双系统武器/魔法、正传标准轻重攻击平衡、L 防御取消、双槽 HUD、全部修复与优化
    # 15a. 原版风双槽 HUD（主圆槽=当前魔法，正下方原生圆框=当前武器）+ 缺蓝闪烁与负值保护
    txt = must_replace(
        txt,
"""  int var2 = 0;
  if (((var2 = ((38 + this->weaponMode) + ((upgradeSelection > 0) ? (4 - upgradeSelection) : 0))) > 41)) {
    var2 = ((38 + (var2 - 41)) - 1);
  }
  aK[var2]->draw(var1, 12, 27, 0);""",
"""  const int mIdx = pspHudIcon(pspMagicSlot, upgradeSelection);
  const int wIdx = pspHudIcon(pspWeaponSlot, upgradeSelection);
  aK[mIdx]->draw(var1, 12, 27, 0);
  const int subX = 22 - (aK[89]->width >> 1);
  const int subY = 56;
  aK[89]->draw(var1, subX - aK[89]->offsetX, subY - aK[89]->offsetY, 0);
  aK[wIdx]->draw(var1, subX + ((aK[89]->width - aK[wIdx]->width) >> 1) - aK[wIdx]->offsetX, subY + ((aK[89]->height - aK[wIdx]->height) >> 1) - aK[wIdx]->offsetY, 0);""",
        "15a_hud_icons",
    )
    txt = must_replace(
        txt,
"""  if (((magic <= 0) && ((magicModeA || this->magicModeC) || magicModeB))) {
    var1->setColor(this->flashColor);
    var1->fillRect(56, 23, ((this->maxMagic * 9) >> 8), 3);
  } else {
    var1->setColor(104191);
    var1->fillRect(56, 23, ((magic * 9) >> 8), 3);
  }""",
"""  if ((pspNoMagicFlash > 0) || ((magic <= 0) && ((magicModeA || this->magicModeC) || magicModeB))) {
    var1->setColor(this->flashColor);
    var1->fillRect(56, 23, ((this->maxMagic * 9) >> 8), 3);
  } else {
    var1->setColor(104191);
    var1->fillRect(56, 23, ((std::max(0, magic) * 9) >> 8), 3);
  }""",
        "15a_hud_magic_bar",
    )

    # 15b. resetWeaponMode：仅清瞬时魔法态，蓝空时才回退雅典娜之刃
    txt = must_replace(
        txt,
"""void Game::resetWeaponMode() {
  magicModeB = false;
  this->magicModeC = false;
  magicModeA = false;
  this->weaponMode = 0;
}""",
"""void Game::resetWeaponMode() {
  magicModeB = false;
  this->magicModeC = false;
  if (magic <= 0) pspWeaponSlot = 0;
  magicModeA = (pspWeaponSlot == 1);
  this->weaponMode = pspWeaponSlot;
}""",
        "15b_resetWeaponMode",
    )

    # 15c. 进关初始化重置状态
    txt = must_replace(
        txt,
        "  this->blocking = false;\n  this->resetWeaponMode();",
        "  this->blocking = false;\n  pspWeaponSlot = 0;\n  pspHeavyQueued = false;\n  pspHeavyPct = 100;\n  pspHeavyWindup = 0;\n  pspDeferSwingSfx = false;\n  pspAirHeavyUsed = false;\n  pspNoMagicFlash = 0;\n  this->resetWeaponMode();",
        "15c_level_init",
    )

    # 15d. 地面裸按重攻击 120ms 抬手前摇（定格起手帧 + 延迟到真正挥刀时播音效）
    txt = must_replace(
        txt,
        "  if (((var2 && (!hangingOnBar)) && (this->health > 0))) {",
        "  if (((var2 && (!hangingOnBar)) && (this->health > 0)) && (!pspDeferSwingSfx)) {",
        "15d_defer_swing_sfx",
    )
    txt = must_replace(
        txt,
        "  bool var7 = this->stepAnim(135, this->frameDelta);",
"""  bool var7 = true;
  bool pspInWindup = false;
  if ((pspHeavyWindup > 0) && ((playerAnim == 60) || (playerAnim == 77))) {
    pspHeavyWindup -= this->frameDelta;
    if (pspHeavyWindup > 0) {
      pspInWindup = true;
      Engine::animDeltaX = 0;
      Engine::animDeltaY = 0;
    } else {
      pspHeavyWindup = 0;
    }
  } else {
    pspHeavyWindup = 0;
  }
  if (!pspInWindup) {
    if (pspDeferSwingSfx) {
      pspDeferSwingSfx = false;
      if (((playerAnim == 60) || (playerAnim == 77)) && (this->health > 0)) {
        this->playSound((magicModeA ? 4 : 6) + (this->randomValue & 1));
      }
    }
    var7 = this->stepAnim(135, this->frameDelta);
  }""",
        "15d_windup_step",
    )

    # 15e. 防御中推左右仅原地转向，不破防 + 防御中按跳直接起跳
    txt = must_replace(
        txt,
"""                if (((this->playerAction == 0) || (this->playerAction == 3))) {
                  facingRight = false;""",
"""                if (this->blocking && Engine::blockHeld) {
                  facingRight = false;
                } else if (((this->playerAction == 0) || (this->playerAction == 3))) {
                  facingRight = false;""",
        "15e_turn_left",
    )
    txt = must_replace(
        txt,
"""                if (((this->playerAction == 0) || (this->playerAction == 3))) {
                  if ((((((this->getCellFlags((this->gA + 1), (gB - 1)) & 1) != 0)""",
"""                if (this->blocking && Engine::blockHeld) {
                  facingRight = true;
                } else if (((this->playerAction == 0) || (this->playerAction == 3))) {
                  if ((((((this->getCellFlags((this->gA + 1), (gB - 1)) & 1) != 0)""",
        "15e_turn_right",
    )
    txt = must_replace(
        txt,
"""              if (this->blocking) {
                this->blocking = false;
                this->setPlayerAction(0);
              } else if ((((((this->playerAction != 24) && (this->playerAction != 26)) && (this->playerAction != 3)) && (this->playerAction != 38)) && (this->playerAction != 30))) {
                this->setPlayerAction(24);
              }""",
"""              if (this->blocking) {
                this->blocking = false;
                var7 = true;
                this->setPlayerAction(24);
              } else if ((((((this->playerAction != 24) && (this->playerAction != 26)) && (this->playerAction != 3)) && (this->playerAction != 38)) && (this->playerAction != 30))) {
                this->setPlayerAction(24);
              }""",
        "15e_block_jump",
    )

    # 15f. 重击中推反方向连击窗口修复 + 宝箱拉杆双向即时交互（清零奔跑首帧滑步）
    txt = must_replace(
        txt,
"""            } else if ((((facingRight && (this->attacking || this->airAttacking)) && (this->grappledEnemy < 0)) && (!this->climbing))) {
              var40 = 150;
              if (((magicModeA && (this->comboIndex > this->magicAComboLength)) || ((!magicModeA) && (this->comboIndex > bladesComboLength)))) {
                var40 = 600;
              }
              if ((attackTimer > var40)) {
                this->attackQueued = true;
                this->queuedFacingRight = false;
              }""",
"""            } else if ((((facingRight && (this->attacking || this->airAttacking)) && (this->grappledEnemy < 0)) && (!this->climbing))) {
              var40 = ((playerAnim == 60) || (playerAnim == 77) || (playerAnim == 69) || (playerAnim == 85)) ? 600 : 150;
              if ((attackTimer > var40)) {
                pspHeavyQueued = false;
                this->attackQueued = true;
                this->queuedFacingRight = false;
              }""",
        "15f_reverse_left",
    )
    txt = must_replace(
        txt,
"""            } else if ((((((!facingRight) && (this->attacking || this->airAttacking)) && (this->grappledEnemy < 0)) && (!this->climbing)) && (!hangingOnBar))) {
              var39 = 150;
              if (((magicModeA && (this->comboIndex > this->magicAComboLength)) || ((!magicModeA) && (this->comboIndex > bladesComboLength)))) {
                var39 = 600;
              }
              if ((attackTimer > var39)) {
                this->attackQueued = true;
                this->queuedFacingRight = true;
              }""",
"""            } else if ((((((!facingRight) && (this->attacking || this->airAttacking)) && (this->grappledEnemy < 0)) && (!this->climbing)) && (!hangingOnBar))) {
              var39 = ((playerAnim == 60) || (playerAnim == 77) || (playerAnim == 69) || (playerAnim == 85)) ? 600 : 150;
              if ((attackTimer > var39)) {
                pspHeavyQueued = false;
                this->attackQueued = true;
                this->queuedFacingRight = true;
              }""",
        "15f_reverse_right",
    )
    txt = must_replace(
        txt,
"""            } else if ((this->playerAction == 0)) {
              if (facingRight) {
                for (int var37 = this->chestLast; (var37 >= 0); (var37--)) {
                  if ((((!chestOpened[var37]) && rectsOverlap(this->chestX[var37], this->chestY[var37], this->chestWidth, this->chestHeight, (this->playerX - this->frontExtent), this->playerY, playerWidth, this->playerHeight)) && (jlang::abs<int>((int)((this->playerY - this->chestY[var37]))) < 11))) {
                    this->setPlayerAction(31);
                    this->playerX = (this->chestX[var37] + (this->chestWidth >> 1));
                  }
                }
              }
              for (int var38 = this->switchLast; (var38 >= 0); (var38--)) {
                if (((facingRight && this->switchIsLever[var38]) && rectsOverlap((this->playerX - (playerWidth >> 1)), (this->playerY - this->playerHeight), playerWidth, this->playerHeight, (this->switchX[var38] - 22), switchY[var38], 44, 22))) {
                  this->hS = var38;
                  this->hT = var38;
                  if ((!this->switchOn[var38])) {
                    this->setPlayerAction(15);
                  } else {
                    this->setPlayerAction(17);
                  }
                  this->playerX = this->switchX[var38];
                  this->switchOn[var38] = (!this->switchOn[var38]);
                }
              }
            }""",
"""            } else if (((this->playerAction == 0) || (this->playerAction == 9))) {
              for (int var37 = this->chestLast; (var37 >= 0); (var37--)) {
                if ((((!chestOpened[var37]) && rectsOverlap(this->chestX[var37], this->chestY[var37], this->chestWidth, this->chestHeight, (this->playerX - this->frontExtent), this->playerY, playerWidth, this->playerHeight)) && (jlang::abs<int>((int)((this->playerY - this->chestY[var37]))) < 11))) {
                  facingRight = true;
                  var7 = true;
                  Engine::animDeltaX = 0;
                  Engine::animDeltaY = 0;
                  this->setPlayerAction(31);
                  this->playerX = (this->chestX[var37] + (this->chestWidth >> 1));
                }
              }
              for (int var38 = this->switchLast; (var38 >= 0); (var38--)) {
                if ((this->switchIsLever[var38] && rectsOverlap((this->playerX - (playerWidth >> 1)), (this->playerY - this->playerHeight), playerWidth, this->playerHeight, (this->switchX[var38] - 22), switchY[var38], 44, 22))) {
                  facingRight = true;
                  var7 = true;
                  Engine::animDeltaX = 0;
                  Engine::animDeltaY = 0;
                  this->hS = var38;
                  this->hT = var38;
                  if ((!this->switchOn[var38])) {
                    this->setPlayerAction(15);
                  } else {
                    this->setPlayerAction(17);
                  }
                  this->playerX = this->switchX[var38];
                  this->switchOn[var38] = (!this->switchOn[var38]);
                }
              }
            }""",
        "15f_chest_lever",
    )

    # 15g. 剥离 case 6 防御；□ 专职武器轻攻击（奔跑首帧直出停步 + 爬梯/吊杆临时双刀不扣蓝）
    txt = must_replace(
        txt,
"""            if (((((((((this->onGround && (!this->balancing)) && (!this->go)) && (!this->usingSwitch)) && (!this->openingChest)) && (this->grappledEnemy < 0)) && (playerAnim != 24)) && (playerAnim != 48)) && (playerAnim != 30))) {
              this->blocking = true;
              this->setPlayerAction(3);
            }""",
"""            /* blocking moved to dedicated L trigger (Engine::blockHeld) */""",
        "15g_strip_case6_block",
    )
    txt = must_replace(
        txt,
"""              if (((this->playerAction != 0) && (this->playerAction != 3))) {
                if (((((!this->onGround) || magicModeB) || this->magicModeC) || (magicModeA && (magic < 0)))) {
                  break;
                }
                var35 = 150;
                if (((magicModeA && (this->comboIndex > this->magicAComboLength)) || ((!magicModeA) && (this->comboIndex > bladesComboLength)))) {
                  var35 = 600;
                }
                if ((attackTimer > var35)) {
                  this->attackQueued = true;
                }
              } else {
                this->blocking = false;
                var7 = true;
                if ((magicModeB && (magic > ((magicBLevel + 1) << 2)))) {
                  this->setPlayerAction(94);
                } else if (((this->magicModeC && (magic > 256)) && (this->pickupLast < 10))) {
                  this->setPlayerAction(95);
                  this->resetWeaponMode();
                } else {
                  magicModeB = false;
                  this->magicModeC = false;
                  if (((!magicModeA) || (magic <= 0))) {
                    this->resetWeaponMode();
                  }
                  this->queuedFacingRight = facingRight;
                  if (((!magicModeA) || (magic > 0))) {
                    this->setPlayerAction(54);
                  }
                }
              }""",
"""              if (((this->playerAction != 0) && (this->playerAction != 3) && (this->playerAction != 9))) {
                if (((!this->onGround) || magicModeB || this->magicModeC)) {
                  break;
                }
                var35 = ((playerAnim == 60) || (playerAnim == 77)) ? 600 : 150;
                if ((attackTimer > var35)) {
                  pspHeavyQueued = false;
                  this->attackQueued = true;
                }
              } else {
                this->blocking = false;
                var7 = true;
                Engine::animDeltaX = 0;
                Engine::animDeltaY = 0;
                pspHeavyQueued = false;
                pspHeavyWindup = 0;
                pspDeferSwingSfx = false;
                pspHeavyPct = 100;
                magicModeB = false;
                this->magicModeC = false;
                if (magicModeA && magic <= 0) {
                  pspWeaponSlot = 0;
                  magicModeA = false;
                  this->weaponMode = 0;
                }
                this->queuedFacingRight = facingRight;
                this->setPlayerAction(54);
              }""",
        "15g_square_ground",
    )
    txt = must_replace(
        txt,
"""              if ((!this->airAttacking)) {
                this->queuedFacingRight = facingRight;
                this->setPlayerAction(67);
              } else {
                var34 = 150;
                if (((magicModeA && (this->comboIndex > this->magicAComboLength)) || ((!magicModeA) && (this->comboIndex > bladesComboLength)))) {
                  var34 = 600;
                }
                if ((attackTimer > var34)) {
                  this->attackQueued = true;
                }
              }
            } else if ((hangingOnBar && (!this->attacking))) {
              if ((this->playerAction != 47)) {
                this->resetWeaponMode();
                this->setPlayerAction(47);
              }
            } else if ((this->climbing && (!this->attacking))) {
              this->resetWeaponMode();
              this->setPlayerAction(36);
            }""",
"""              if ((!this->airAttacking)) {
                var7 = true;
                pspHeavyQueued = false;
                pspHeavyWindup = 0;
                pspDeferSwingSfx = false;
                pspHeavyPct = 100;
                this->queuedFacingRight = facingRight;
                this->setPlayerAction(67);
              } else {
                var34 = ((playerAnim == 69) || (playerAnim == 85)) ? 600 : 150;
                if ((attackTimer > var34)) {
                  pspHeavyQueued = false;
                  this->attackQueued = true;
                }
              }
            } else if ((hangingOnBar && (!this->attacking))) {
              if ((this->playerAction != 47)) {
                pspDeferSwingSfx = false;
                magicModeA = false;
                this->weaponMode = 0;
                this->setPlayerAction(47);
              }
            } else if ((this->climbing && (!this->attacking))) {
              pspDeferSwingSfx = false;
              magicModeA = false;
              this->weaponMode = 0;
              this->setPlayerAction(36);
            }""",
        "15g_square_air_climb",
    )

    # 15h. 状态兜底 + L 防御/轻击取消前置 + 安全切武器(L+△)/切魔法(L+R) + 放魔法(R) + 重攻击(△)
    txt = must_replace(
        txt,
"""      if (((this->heldKey != 6) && this->blocking)) {
        this->blocking = false;
        this->setPlayerAction(0);
      }""",
"""      if (pspNoMagicFlash > 0) {
        pspNoMagicFlash -= this->frameDelta;
        if (pspNoMagicFlash < 0) pspNoMagicFlash = 0;
      }
      if (this->blocking && (this->playerAction != 3) && (this->playerAction != 97) && (this->playerAction != 27)) {
        this->blocking = false;
      }
      if (this->onGround || this->onPlatform || this->climbing || hangingOnBar || ledgeHanging) {
        pspAirHeavyUsed = false;
      } else if ((playerAnim == 69) || (playerAnim == 85)) {
        pspAirHeavyUsed = true;
      }
      if (!this->attacking && !this->airAttacking) {
        pspHeavyWindup = 0;
        pspDeferSwingSfx = false;
        pspHeavyPct = 100;
      }
      if (!this->attackQueued) pspHeavyQueued = false;
      if (magicModeB && (this->playerAction != 94)) {
        magicModeB = false;
      }
      const bool canBlockBase = !qteActive && this->cameraPanX < 0 &&
          this->onGround && !gl && this->health > 0 && this->grappledEnemy < 0 &&
          !this->balancing && !this->go && !this->usingSwitch && !this->openingChest &&
          !this->climbing && !hangingOnBar;
      const bool canLightCancel = this->attacking && (playerAnim != 60) && (playerAnim != 77) && Engine::blockPressed;
      const bool canIdleBlock = Engine::blockHeld &&
          (this->playerAction == 0 || this->playerAction == 9 ||
           this->playerAction == 27 || this->playerAction == 28 || this->playerAction == 29);
      if ((!Engine::blockHeld) && this->blocking) {
        this->blocking = false;
        var7 = true;
        this->setPlayerAction(0);
      } else if (!this->blocking && canBlockBase && (canIdleBlock || canLightCancel)) {
        this->blocking = true;
        this->attackQueued = false;
        pspHeavyQueued = false;
        pspHeavyWindup = 0;
        pspDeferSwingSfx = false;
        pspHeavyPct = 100;
        var7 = true;
        Engine::animDeltaX = 0;
        Engine::animDeltaY = 0;
        this->setPlayerAction(3);
      }
      if (!qteActive && this->cameraPanX < 0) {
        if (Engine::switchWeaponPressed) {
          pspWeaponSlot = (pspWeaponSlot == 0) ? 1 : 0;
          if (!this->attacking && !this->airAttacking && !this->climbing && !hangingOnBar &&
              !magicModeB && !this->magicModeC) {
            magicModeA = (pspWeaponSlot == 1);
            this->weaponMode = pspWeaponSlot;
            if (this->playerAction == 0) {
              var7 = true;
              this->setPlayerAction(0);
            } else if (this->playerAction == 3) {
              var7 = true;
              this->setPlayerAction(3);
            }
          }
        }
        if (Engine::switchMagicPressed) {
          pspMagicSlot = (pspMagicSlot == 2) ? 3 : 2;
        }
        if (Engine::heavyPressed && !this->openingChest && !this->go && !this->usingSwitch && this->grappledEnemy < 0) {
          const bool wantDir = (this->heldKey == 2) ? false : ((this->heldKey == 5) ? true : facingRight);
          if (this->onGround && !this->onPlatform) {
            if (this->playerAction == 0 || this->playerAction == 3 || this->playerAction == 9) {
              this->blocking = false;
              var7 = true;
              pspHeavyQueued = false;
              pspHeavyPct = 70;
              pspHeavyWindup = 120;
              pspDeferSwingSfx = true;
              Engine::animDeltaX = 0;
              Engine::animDeltaY = 0;
              magicModeB = false;
              this->magicModeC = false;
              if (magicModeA && magic <= 0) { pspWeaponSlot = 0; magicModeA = false; this->weaponMode = 0; }
              facingRight = wantDir;
              this->queuedFacingRight = wantDir;
              this->comboIndex = magicModeA ? this->magicAComboLength : bladesComboLength;
              this->fR = false;
              this->setPlayerAction(54);
            } else if (this->attacking && !this->climbing && !hangingOnBar && (playerAnim != 60) && (playerAnim != 77)) {
              if (attackTimer > 150) {
                this->queuedFacingRight = wantDir;
                pspHeavyQueued = true;
                this->attackQueued = true;
              }
            }
          } else if (!this->onGround && !this->onPlatform && !this->climbing && !hangingOnBar && playerAnim != 120 && playerAnim != 121 && !this->attacking && this->playerAction != 37 && !pspAirHeavyUsed) {
            if (magicModeA && magic <= 0) { pspWeaponSlot = 0; magicModeA = false; this->weaponMode = 0; }
            if (!this->airAttacking) {
              var7 = true;
              pspAirHeavyUsed = true;
              pspHeavyPct = 70;
              pspHeavyWindup = 0;
              pspDeferSwingSfx = false;
              facingRight = wantDir;
              this->queuedFacingRight = wantDir;
              this->comboIndex = (2 - ((bladesLevel < 3) ? 1 : 0));
              this->setPlayerAction(67);
            } else if ((playerAnim != 69) && (playerAnim != 85)) {
              if (attackTimer > 150) {
                this->queuedFacingRight = wantDir;
                pspHeavyQueued = true;
                this->attackQueued = true;
              }
            }
          }
        }
        if ((Engine::magicHeld || Engine::magicPressed) && !this->openingChest && !this->go && !this->usingSwitch &&
            this->onGround && this->grappledEnemy < 0 && !this->onPlatform &&
            (this->playerAction == 0 || this->playerAction == 3 || this->playerAction == 9)) {
          if (pspMagicSlot == 2 && Engine::magicHeld) {
            if (magic > ((magicBLevel + 1) << 2)) {
              this->blocking = false;
              var7 = true;
              Engine::animDeltaX = 0;
              Engine::animDeltaY = 0;
              magicModeB = true;
              this->magicModeC = false;
              this->setPlayerAction(94);
            } else if (Engine::magicPressed) {
              pspNoMagicFlash = 500;
            }
          } else if (pspMagicSlot == 3 && Engine::magicPressed) {
            if (magic >= 256 && this->pickupLast < 10) {
              this->blocking = false;
              var7 = true;
              Engine::animDeltaX = 0;
              Engine::animDeltaY = 0;
              magicModeB = false;
              this->magicModeC = true;
              this->setPlayerAction(95);
              this->resetWeaponMode();
            } else if (magic < 256) {
              pspNoMagicFlash = 500;
            }
          }
        }
      }
      if (!this->attacking && !this->airAttacking && !this->climbing && !hangingOnBar &&
          !magicModeB && !this->magicModeC && (this->weaponMode != pspWeaponSlot)) {
        magicModeA = (pspWeaponSlot == 1);
        this->weaponMode = pspWeaponSlot;
        if (this->playerAction == 0) {
          var7 = true;
          this->setPlayerAction(0);
        } else if (this->playerAction == 3) {
          var7 = true;
          this->setPlayerAction(3);
        }
      }
      Engine::switchWeaponPressed = false;
      Engine::switchMagicPressed = false;
      Engine::heavyPressed = false;
      Engine::magicPressed = false;
      Engine::blockPressed = false;""",
        "15h_core_actions",
    )

    # 15i. 美杜莎引导由 Engine::magicHeld (R) 维持 + 大剑扣蓝下限钳位到 0
    txt = must_replace(
        txt,
"""      if ((((this->heldKey != 8) || (magic <= 0)) && (this->playerAction == 94))) {
        this->setPlayerAction(0);
        if ((magic <= 0)) {
          magic = 0;
        }
        this->resetWeaponMode();
      }
      if (((this->heldKey == 8) && (this->playerAction == 94))) {
        magic -= 12;
      }""",
"""      if ((((!Engine::magicHeld) || (magic <= 0)) && (this->playerAction == 94))) {
        this->setPlayerAction(0);
        if ((magic <= 0)) {
          magic = 0;
        }
        this->resetWeaponMode();
      }
      if ((Engine::magicHeld && (this->playerAction == 94))) {
        magic -= 12;
      }""",
        "15i_medusa_hold",
    )
    txt = must_replace(
        txt,
"""            if (magicModeA) {
              magic = (magic - ((fN[this->comboIndex] << 1) + fN[this->comboIndex]));
            }""",
"""            if (magicModeA) {
              magic = (magic - ((fN[this->comboIndex] << 1) + fN[this->comboIndex]));
              if (magic < 0) magic = 0;
            }""",
        "15i_artemis_mana_clamp",
    )

    # 15j. 阶梯派生衔接 + 前摇停帧与无判定 + 轻重无霸体（陷阱清 blocking）+ 大剑空战主框修复
    txt = must_replace(
        txt,
"""        } else if ((this->attacking && this->attackQueued)) {
          facingRight = this->queuedFacingRight;
          this->setPlayerAction(54);
          attackTimer = 0;
          this->attackQueued = false;""",
"""        } else if ((this->attacking && this->attackQueued)) {
          facingRight = this->queuedFacingRight;
          pspHeavyWindup = 0;
          pspDeferSwingSfx = false;
          if (magicModeA && magic <= 0) {
            pspWeaponSlot = 0;
            magicModeA = false;
            this->weaponMode = 0;
          }
          if (pspHeavyQueued) {
            pspHeavyQueued = false;
            pspHeavyPct = (this->comboIndex <= 0) ? 70 : ((this->comboIndex == 1) ? 85 : 100);
            this->comboIndex = magicModeA ? this->magicAComboLength : bladesComboLength;
            this->fR = false;
          } else {
            pspHeavyPct = 100;
          }
          this->setPlayerAction(54);
          attackTimer = 0;
          this->attackQueued = false;""",
        "15j_ground_queue",
    )
    txt = must_replace(
        txt,
"""        } else {
          this->setPlayerAction(67);
          facingRight = this->queuedFacingRight;
          this->attackQueued = false;
        }""",
"""        } else {
          pspHeavyWindup = 0;
          pspDeferSwingSfx = false;
          if (magicModeA && magic <= 0) {
            pspWeaponSlot = 0;
            magicModeA = false;
            this->weaponMode = 0;
          }
          if (pspHeavyQueued) {
            pspHeavyQueued = false;
            pspAirHeavyUsed = true;
            const int airFinIdx = (2 - ((bladesLevel < 3) ? 1 : 0));
            pspHeavyPct = (this->comboIndex <= 0) ? 70 : ((this->comboIndex >= airFinIdx) ? 100 : 85);
            this->comboIndex = airFinIdx;
          } else {
            pspHeavyPct = 100;
          }
          this->setPlayerAction(67);
          facingRight = this->queuedFacingRight;
          this->attackQueued = false;
        }""",
        "15j_air_queue",
    )
    txt = must_replace(
        txt,
"""  if (((!this->attacking) && (!this->airAttacking))) {
    attackTimer = 0;
  } else {
    attackTimer = (attackTimer + this->frameDelta);
  }""",
"""  if (((!this->attacking) && (!this->airAttacking))) {
    attackTimer = 0;
  } else if (!pspInWindup && (pspHeavyWindup <= 0)) {
    attackTimer = (attackTimer + this->frameDelta);
  }""",
        "15j_attackTimer_windup",
    )
    txt = must_replace(
        txt,
"""  if ((((((((((((this->health >= this->healthPrev) && (!this->blockedHit)) || (this->grappledEnemy >= 0)) || gl) || this->go) || this->attacking) || (playerAnim == 60)) || (playerAnim == 77)) || (this->health <= 0)) || (!this->onGround)) || ((this->playerX == this->checkpointX) && (this->playerY == this->checkpointY)))) {
    if ((((hangingOnBar && (this->health < this->healthPrev)) && (!gl)) && (!this->attacking))) {""",
"""  if (((this->health >= this->healthPrev) && (!this->blockedHit)) || (this->grappledEnemy >= 0) || gl || this->go || (this->health <= 0) || (!this->onGround) || ((this->playerX == this->checkpointX) && (this->playerY == this->checkpointY))) {
    if (hangingOnBar && (this->health < this->healthPrev) && (!gl)) {""",
        "15j_no_superarmor_enemy",
    )
    txt = must_replace(
        txt,
"""        if (((((((((!gl) && (!this->go)) && (!this->attacking)) && (playerAnim != 52)) && (playerAnim != 53)) && (playerAnim != 60)) && (playerAnim != 77)) && this->onGround)) {
          this->setPlayerAction(5);
        }""",
"""        if ((!gl) && (!this->go) && (playerAnim != 52) && (playerAnim != 53) && this->onGround) {
          this->blocking = false;
          this->setPlayerAction(5);
        }""",
        "15j_no_superarmor_hazard",
    )
    txt = must_replace(
        txt,
        "  this->getBoxesAt(this->playerX, this->playerY, 135, this->playerBoxes, facingRight);",
"""  this->getBoxesAt(this->playerX, this->playerY, 135, this->playerBoxes, facingRight);
  if (pspInWindup || (pspHeavyWindup > 0)) {
    for (int pbi = 0; pbi < this->playerBoxes.length(); ++pbi) this->playerBoxes[pbi] = 0;
  }""",
        "15j_boxes_windup",
    )
    txt = must_replace(
        txt,
        "if ((((magicModeA && (!this->airAttacking)) && (hj < 3)) || ((!magicModeA) && (!magicModeB)))) {",
        "if (((magicModeA && (hj < 3)) || ((!magicModeA) && (!magicModeB)))) {",
        "15j_artemis_air_dmg",
    )
    txt = must_replace(
        txt,
        "int var24 = (magicModeA ? (fN[this->comboIndex] << magicALevel) : (fM[this->comboIndex] << bladesLevel));",
        "int var24 = (magicModeA ? (fN[this->comboIndex] << magicALevel) : (fM[this->comboIndex] << bladesLevel));\n            if (pspHeavyPct != 100) var24 = (var24 * pspHeavyPct + 50) / 100;",
        "15j_heavy_dmg1",
    )
    txt = must_replace(
        txt,
        "int var108 = (magicModeA ? (fN[this->comboIndex] << magicALevel) : (fM[this->comboIndex] << bladesLevel));",
        "int var108 = (magicModeA ? (fN[this->comboIndex] << magicALevel) : (fM[this->comboIndex] << bladesLevel));\n            if (pspHeavyPct != 100) var108 = (var108 * pspHeavyPct + 50) / 100;",
        "15j_heavy_dmg2",
    )

    # 15k. 教程触发时自动分流至对应武器/魔法槽
    txt = must_replace(
        txt,
"""      if ((this->cv > 3)) {
        int var1 = ((this->cv - 3) - 1);
        this->weaponMode = var1;
        magicModeA = (this->weaponMode == 1);
        magicModeB = (this->weaponMode == 2);
        this->magicModeC = (this->weaponMode == 3);
      }""",
"""      if ((this->cv > 3)) {
        int var1 = ((this->cv - 3) - 1);
        if (var1 <= 1) {
          pspWeaponSlot = var1;
          magicModeA = (pspWeaponSlot == 1);
          this->weaponMode = pspWeaponSlot;
        } else {
          pspMagicSlot = var1;
        }
      }""",
        "15k_tutorial_slot",
    )

    # 15l. 帮助/制作人员滚动框高度与对话顶部裁剪回归修复
    txt = must_replace(
        txt,
        "this->a(var1, var2, 17, 42, 200, 250, this->hU);",
        "this->a(var1, var2, 17, 42, 200, kScreenH - 80, this->hU);",
        "15l_help_scroll_height",
    )
    txt = must_replace(
        txt,
        "this->setClip(var1, (-uiX()), hX, viewW, hZ);",
        "this->setClip(var1, (-uiX()), hX - 4, viewW, hZ + 4);",
        "15l_dialogue_clip",
    )

    path.write_text(txt, encoding="utf-8")


if __name__ == "__main__":
    patch(Path(sys.argv[1]))
