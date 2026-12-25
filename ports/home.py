"""В какой папке карты живёт порт: туда ляжет программа, и туда же человек положит файлы игры.

Подсказывают четверо: автор в описании, готовый архив, прошлый список и сама программа — она-то эти файлы и ищет.
"""
import re

NEVER = re.compile(r"(?:^|[-_ .])(?:saves?|patch(?:es)?|mods?|logs?|chest|clocks?|shaders?|cache|assets|textures?|config|backups?|te?mp|src|include|libs?)$", re.I)        # не дом, а полка в нём: сохранения, заплатки, моды


def choose(how, lies, was, said, names):
    """how — howto.read; lies — где программа лежит в архиве, готовом для карты (пусто — место выбираем мы); was — папка из прошлого списка;
    said — {папка: сколько раз её называет программа}, None — не спрашивали; names — как зовут порт, первым — имя записи."""
    told, known, heard = how["folder"], {_low(f): f for f in said or {}}, _heard(said or {}, [*names, _low(how["folder"])])
    if lies:
        here = lies if lies.lower() != "switch/" else ""
        if said is None:
            return told or lies
        if _in(told, known) and not (how["sure"] and _in(here, known)):
            return told
        if _in(here, known):
            return here
        if told and not (how["sure"] and here):         # автор показал программу не там, где она лежит в архиве: описание устарело
            return told
        return _best(heard, names) if heard else here or told or lies
    if was and (not heard or _in(was, known)):          # где ни положи, программа найдёт: пусть остаётся, где была
        return was
    if told and (how["sure"] or not heard or _in(told, known)):
        return told
    return _best(heard, names) if heard else told or "switch/%s/" % names[0]


def doubt(how, lies, was):
    """Надо ли спросить саму программу: подсказки расходятся, или их нет."""
    told = how["folder"].lower()
    if lies:
        return told != lies.lower()
    return not (told and how["sure"] and was.lower() in ("", told))


def _low(folder):
    return folder.lower().removeprefix("switch/").strip("/")


def _in(folder, known):
    return bool(folder) and _low(folder) in known


def _heard(said, names):
    """Чему из названного верить на слово. Чужую папку, раз упомянутую, программа обычно несёт в себе от порта, который взяли за основу."""
    return {f: n for f, n in said.items() if not NEVER.search(f) and (n > 1 or _alike(f, names))}


def _best(said, names):
    """Похожая на имя порта, а из похожих — названная чаще."""
    return "switch/%s/" % max(said, key=lambda f: (_alike(f, names), said[f], f))


def _alike(folder, names):
    f = _plain(folder)
    return len(f) > 2 and any(f in p or p in f for p in map(_plain, names) if len(p) > 2)


def _plain(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())
