"""Где искать порты: поиск GitHub, известные авторы, каталоги PortHub и Homebrew App Store."""
import datetime
import json
import re
import unittest

from ports import find, net
from tests.server import Server


def repo(name, releases=1, created="2024-01-01", **k):
    return {"nameWithOwner": name, "createdAt": created + "T00:00:00Z", "isFork": k.get("fork", False), "releases": {"totalCount": releases}}


class GitHub:
    """Отвечает на поиск, как GitHub: по странице и не больше тысячи находок на вопрос."""

    def __init__(self, repos, most=1000):
        self.repos, self.most, self.asked = repos, most, []

    def graphql(self, query, **v):
        self.asked.append(v)
        if "login" in v:
            mine = [r for r in self.repos if r["nameWithOwner"].split("/")[0] == v["login"]]
            return {"repositoryOwner": {"repositories": self.page(mine, v)} if mine else None}
        m = re.search(r"created:(\S+)\.\.(\S+)", v["q"])
        got = [r for r in self.repos if not m or m[1] <= r["createdAt"][:10] <= m[2]]
        return {"search": dict(self.page(got[:self.most], v), repositoryCount=len(got))}

    def page(self, got, v):
        at = int(v.get("after") or 0)
        return {"nodes": got[at:at + v["n"]], "pageInfo": {"hasNextPage": at + v["n"] < len(got), "endCursor": str(at + v["n"])}}


class Search(unittest.TestCase):
    def test_reads_every_page(self):
        gh = GitHub([repo("a/%d" % i) for i in range(130)])
        self.assertEqual(len(find.search(gh, "switch")), 130)

    def test_page_too_heavy_is_asked_by_parts(self):
        class Tired(GitHub):
            def graphql(self, query, **v):
                if v["n"] > most:
                    raise net.Heavy("слишком велик")
                return super().graphql(query, **v)
        gh, most = Tired([repo("a/%d" % i) for i in range(130)]), 20
        self.assertEqual(len(find.search(gh, "switch")), 130)
        most = 0
        with self.assertRaises(net.Refused):
            find.search(gh, "switch")

    def test_more_than_github_shows_is_split_by_date(self):
        gh = GitHub([repo("a/%d" % i, created="20%02d-%02d-10" % (17 + i % 9, 1 + i % 12)) for i in range(400)], most=100)
        self.assertEqual(len(find.search(gh, "switch", most=100)), 400)

    def test_a_day_too_full_to_split_gives_what_it_can(self):
        gh = GitHub([repo("a/%d" % i, created="2024-05-05") for i in range(150)], most=100)
        self.assertEqual(len(find.search(gh, "switch", most=100)), 100)

    def test_repository_without_releases_is_not_a_candidate(self):
        gh = GitHub([repo("a/good"), repo("a/none", releases=0)])
        self.assertEqual(sorted(find.search(gh, "switch")), ["a/good"])

    def test_question_is_cheap(self):
        """Лимит GitHub считает не вопросы, а вложенные списки: о файлах выпусков поиск не спрашивает, зато страница у него самая большая."""
        gh = GitHub([repo("a/one")])
        find.search(gh, "switch")
        find.authors(gh, ["a"])
        self.assertEqual([v["n"] for v in gh.asked], [100, 100])
        self.assertNotIn("releaseAssets", find.SEARCH + find.AUTHOR)


class Authors(unittest.TestCase):
    def test_other_works_of_a_known_author(self):
        gh = GitHub([repo("me/one"), repo("me/two"), repo("other/three")])
        self.assertEqual(sorted(find.authors(gh, ["me", "gone"])), ["me/one", "me/two"])


class PortHub(unittest.TestCase):
    ROW = {"id": "1", "published": True, "date": "2026-12-18", "title": "Psi-Ops", "platform": "Playstation 2", "type": "Нативный порт", "status": "Играбельно", "repo": "https://github.com/ModSeS/Psi-Ops-Switch"}

    def read(self, *rows):
        with Server({"/catalog": json.dumps(rows).encode()}) as s:
            return find.porthub(s.url + "/catalog")

    def test_row(self):
        self.assertEqual(self.read(self.ROW), [{"repo": "ModSeS/Psi-Ops-Switch", "kind": "native", "state": "playable", "platform": "PlayStation 2", "title": "Psi-Ops"}])

    def test_link_deeper_than_the_repository(self):
        for tail in ("/", ".git", "/releases/tag/1", "/tree/codex/switch-port", "?tab=readme"):
            self.assertEqual(self.read(dict(self.ROW, repo="https://github.com/A/b-nx" + tail))[0]["repo"], "A/b-nx", tail)

    def test_other_sites_are_skipped(self):
        self.assertEqual(self.read(dict(self.ROW, repo="https://example.com/a/b"), dict(self.ROW, repo=""), dict(self.ROW, published=False)), [])

    def test_unknown_words_do_not_break_it(self):
        self.assertEqual(self.read(dict(self.ROW, type="Новое", status="?"))[0]["kind"], "")


class Links(unittest.TestCase):
    """Чужой каталог любого вида: нужны одни ссылки на репозитории."""

    def read(self, body):
        with Server({"/list": body.encode()}) as s:
            return find.links(s.url + "/list")

    def test_links_and_fields(self):
        self.assertEqual(self.read("""{"url": "https://github.com/a/b-nx", "repo": "c/d.nx", "icon": "https://raw.githubusercontent.com/e/f/HEAD/icon.jpg"}
            [x](https://github.com/g/h_nx/releases/latest) http://github.com/i/j.git, github.com/a/B-NX"""), ["a/b-nx", "c/d.nx", "g/h_nx", "i/j"])

    def test_pages_that_are_not_repositories(self):
        self.assertEqual(self.read("https://github.com/a/b https://github.com/topics/switch https://github.com/orgs/x/repositories https://github.com/sponsors/me https://github.com/only"), ["a/b"])

    def test_empty_answer_is_a_mistake(self):
        with self.assertRaises(ValueError):
            self.read("<html>nothing here</html>")


class Store(unittest.TestCase):
    def read(self, body):
        with Server({"/repo.json": body}) as s:
            return find.store(s.url + "/repo.json")

    def test_one_repository_for_several_packages(self):
        got = self.read(json.dumps({"packages": [
            {"name": "fheroes2", "url": "https://github.com/ihhub/fheroes2", "category": "game", "title": "fheroes2", "version": "1"}, {"name": "q3", "url": "https://github.com/a/OpenArenaNX/", "category": "game", "title": "Q3"},
            {"name": "oa", "url": "https://github.com/a/OpenArenaNX", "category": "game", "title": "OA"}, {"name": "ftpd", "url": "https://github.com/m/ftpd", "category": "tool", "title": "ftpd"}, {"name": "x", "url": "n/a", "category": "game", "title": ""}]}).encode())
        self.assertEqual(got["ihhub/fheroes2"], [{"name": "fheroes2", "category": "game", "title": "fheroes2"}])
        self.assertEqual([p["name"] for p in got["a/openarenanx"]], ["q3", "oa"])
        self.assertEqual(sorted(got), ["a/openarenanx", "ihhub/fheroes2", "m/ftpd"])

    def test_empty_answer_is_a_mistake(self):
        for body in (b'{"packages": []}', b"{}", b"<html>"):
            with self.assertRaises(ValueError):
                self.read(body)


class Questions(unittest.TestCase):
    """Всё заново спрашиваем раз в неделю, а в остальные дни — только о том, что обновилось."""
    DAY = datetime.date(2026, 12, 25)

    def test_first_time_everything(self):
        self.assertEqual(find.questions(["a", "b"], {}, self.DAY), (["a", "b"], True))

    def test_next_day_only_fresh(self):
        self.assertEqual(find.questions(["a"], {"full": "2026-12-22", "last": "2026-12-24"}, self.DAY), (["a pushed:>=2026-12-22"], False))

    def test_missed_days_are_not_lost(self):
        self.assertEqual(find.questions(["a"], {"full": "2026-12-20", "last": "2026-12-20"}, self.DAY), (["a pushed:>=2026-12-18"], False))

    def test_a_week_later_everything_again(self):
        self.assertEqual(find.questions(["a"], {"full": "2026-12-18", "last": "2026-12-24"}, self.DAY), (["a"], True))


if __name__ == "__main__":
    unittest.main()
