#!/usr/bin/env python3
"""Apply Chinese UI, layout, and boot-flow patches to generated psp/GamePsp.cpp."""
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

    # 1. toOrbDigits / toZhDigits 辅助函数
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

    # 14. 底栏浮空数字风格统一（连击数、献祭门剩余数、竞技场击杀数）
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

    # 15. 修复帮助/制作人员滚动框高度（避免被 32px 底栏遮挡）与对话顶部裁剪
    txt = must_replace(
        txt,
        "this->a(var1, var2, 17, 42, 200, 250, this->hU);",
        "this->a(var1, var2, 17, 42, 200, kScreenH - 80, this->hU);",
        "15_help_scroll_height",
    )
    txt = must_replace(
        txt,
        "this->setClip(var1, (-uiX()), hX, viewW, hZ);",
        "this->setClip(var1, (-uiX()), hX - 4, viewW, hZ + 4);",
        "15_dialogue_clip",
    )

    path.write_text(txt, encoding="utf-8")


if __name__ == "__main__":
    patch(Path(sys.argv[1]))
