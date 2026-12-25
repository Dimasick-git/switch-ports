"""Что GitHub знает о репозитории: описание, лицензия, выпуски и файлы."""
import re
import unittest

from ports import net, repos

NODE = {"nameWithOwner": "New/Name", "description": " A port ", "licenseInfo": {"spdxId": "MIT"}, "stargazerCount": 5, "isArchived": False, "isFork": True, "isPrivate": False, "homepageUrl": None,
        "parent": {"nameWithOwner": "up/stream"}, "repositoryTopics": {"nodes": [{"topic": {"name": "switch"}}]}, "readme": {"text": "# Hi"}, "createdAt": "2024-01-01T00:00:00Z",
        "isLocked": False, "isDisabled": False, "hasIssuesEnabled": True, "isBlankIssuesEnabled": True, "issueTemplates": None,
        "releases": {"nodes": [{"tagName": "v1", "name": "First", "isDraft": False, "isPrerelease": True, "publishedAt": "2024-02-01T10:00:00Z", "description": "notes",
                                "releaseAssets": {"nodes": [{"name": "a.nro", "size": 5, "digest": "sha256:ab", "downloadUrl": "https://github.com/New/Name/releases/download/v1/a.nro", "updatedAt": "2024-02-01T10:00:00Z"}]}}]}}


class GitHub:
    def __init__(self, *known):
        self.known, self.asked = {k.lower(): v for k, v in known}, []

    def graphql(self, query, **v):
        self.asked.append(query)
        return {a: self.known.get((o + "/" + n).lower()) for a, o, n in re.findall(r'(r\d+): repository\(owner: "([^"]+)", name: "([^"]+)"\)', query)}


class Read(unittest.TestCase):
    def test_everything_about_one(self):
        got = repos.read(GitHub(("old/name", NODE)), ["Old/Name"])["old/name"]
        self.assertEqual((got["repo"], got["about"], got["license"], got["stars"], got["fork"], got["parent"], got["topics"], got["readme"]),
                         ("New/Name", "A port", "MIT", 5, True, "up/stream", ["switch"], "# Hi"))
        r = got["releases"][0]
        self.assertEqual((r["tag"], r["date"], r["pre"], r["draft"], r["notes"]), ("v1", "2024-02-01T10:00:00Z", True, False, "notes"))
        self.assertEqual(r["files"], [{"name": "a.nro", "size": 5, "digest": "sha256:ab", "url": "https://github.com/New/Name/releases/download/v1/a.nro", "updated": "2024-02-01T10:00:00Z"}])

    def test_missing_ones_are_absent(self):
        self.assertEqual(repos.read(GitHub(), ["gone/away"]), {})

    def test_asks_in_batches(self):
        gh = GitHub(*(("a/%d" % i, NODE) for i in range(45)))
        self.assertEqual(len(repos.read(gh, ["a/%d" % i for i in range(45)], step=20)), 45)
        self.assertEqual(len(gh.asked), 3)

    def test_question_too_heavy_is_split(self):
        class Tired(GitHub):
            def graphql(self, query, **v):
                if query.count("repository(") > most:
                    raise net.Heavy("слишком велик")
                return super().graphql(query, **v)
        gh, most = Tired(*(("a/%d" % i, NODE) for i in range(11))), 3
        self.assertEqual(sorted(repos.read(gh, ["a/%d" % i for i in range(11)], step=8)), sorted("a/%d" % i for i in range(11)))
        most = 0
        with self.assertRaises(net.Refused):
            repos.read(gh, ["a/1", "a/2"])

    def test_names_that_are_not_names_are_not_asked(self):
        gh = GitHub()
        repos.read(gh, ['a/b"){x}', "nothing", "a/b/c"])
        self.assertEqual(gh.asked, [])

    def test_whether_the_author_takes_reports(self):
        def of(**k):
            got = repos.read(GitHub(("a/b", dict(NODE, **k))), ["a/b"])["a/b"]
            return got["issues"], got["template"]
        self.assertEqual(of(), (True, ""))
        for k in ({"hasIssuesEnabled": False}, {"isArchived": True}, {"isLocked": True}, {"isDisabled": True}, {"isBlankIssuesEnabled": False}, {"isBlankIssuesEnabled": False, "issueTemplates": []}):
            self.assertEqual(of(**k), (False, ""), k)
        files = [{"filename": n} for n in ("feature_request.md", "bug_report.yml", "crash.md", "config.yml")]
        self.assertEqual(of(issueTemplates=files), (True, ""))                                       # пустое можно — шаблон ни к чему
        self.assertEqual(of(isBlankIssuesEnabled=False, issueTemplates=files), (True, "crash.md"))   # в .md свой текст вписать можно, в форму .yml — нет
        self.assertEqual(of(isBlankIssuesEnabled=False, issueTemplates=files[:2]), (True, "feature_request.md"))
        self.assertEqual(of(isBlankIssuesEnabled=False, issueTemplates=files[1:2] + files[3:]), (True, "bug_report.yml"))
        self.assertEqual(of(isBlankIssuesEnabled=False, issueTemplates=[{"filename": "other.md"}, {"filename": "ask me.yml"}]), (True, "other.md"))

    def test_empty_fields(self):
        bare = dict(NODE, description=None, licenseInfo=None, parent=None, readme=None)
        got = repos.read(GitHub(("a/b", bare)), ["a/b"])["a/b"]
        self.assertEqual((got["about"], got["license"], got["parent"], got["readme"]), ("", "", "", ""))


class WithFiles(unittest.TestCase):
    """Из большого списка — те, у кого в выпусках есть файл, названный для Switch."""

    def test_only_those_with_files_for_switch(self):
        def node(repo, *names, draft=False):
            return {"nameWithOwner": repo, "isPrivate": False, "releases": {"nodes": [{"isDraft": draft, "releaseAssets": {"nodes": [{"name": n} for n in names]}}]}}
        api = GitHub(("a/one", node("A/One", "one-win64.zip", "one-switch.zip")), ("b/two", node("b/two", "two.zip")), ("c/three", node("c/three", "three.nro", draft=True)))
        self.assertEqual(repos.with_files(api, ["a/one", "b/two", "c/three", "gone/away"]), ["A/One"])

    def test_those_worth_opening(self):
        """Кого нашёл поиск, тот о Switch уже сказал: файлу его имени говорить не обязательно, лишь бы он не был явно чужим."""
        def node(repo, *names, draft=False):
            return {"nameWithOwner": repo, "isPrivate": False, "releases": {"nodes": [{"isDraft": draft, "releaseAssets": {"nodes": [{"name": n} for n in names]}}]}}
        files = {"a/good": ["a.nro"], "a/plain": ["game.zip"], "a/packed": ["Game_NX.7z"], "a/system": ["game.nsp"], "a/pc": ["game-windows.zip"], "a/none": []}
        api = GitHub(*((n, node(n, *f)) for n, f in files.items()), ("a/draft", node("a/draft", "a.nro", draft=True)))
        self.assertEqual(repos.perhaps(api, [*files, "a/draft"]), ["a/good", "a/packed", "a/plain", "a/system"])


class Glance(unittest.TestCase):
    """Быстрый взгляд на многих сразу: только имя, описание и темы."""

    def test_many_at_once(self):
        asked = []

        class Api:
            def graphql(self, q, **v):
                asked.append(q)
                n = q.count("repository(")
                return {"r%d" % i: None if i == 1 else {"nameWithOwner": "A/B%d" % i, "description": None if i else " Port ", "isPrivate": False, "repositoryTopics": {"nodes": [{"topic": {"name": "libnx"}}]}} for i in range(n)}
        got = repos.glance(Api(), ["a/b%d" % i for i in range(5)], step=3)
        self.assertEqual(len(asked), 2)
        self.assertEqual(got["a/b0"], {"repo": "A/B0", "about": "Port", "topics": ["libnx"]})
        self.assertEqual(sorted(got), ["a/b0", "a/b2", "a/b3"])


class Downloads(unittest.TestCase):
    def test_all_versions_of_the_same_file_count(self):
        """Вышла новая версия — порт не становится неизвестным: у прежних файлов другие только цифры."""
        def release(**files):
            return {"releaseAssets": {"nodes": [{"name": n.replace("__", "."), "downloadCount": k} for n, k in files.items()]}}
        node = {"nameWithOwner": "New/Name", "isPrivate": False, "releases": {"nodes": [release(**{"Game-v1.10.nro": 5, "Game-win-v1.10.zip": 900}), release(**{"game-v1.9.nro": 7, "Second.nro": 3})]}}
        got = repos.downloads(GitHub(("old/name", node)), [("Old/Name", "Game-v1.10.nro"), ("Old/Name", "Second.nro"), ("gone/away", "x.nro")])
        self.assertEqual(got, {("Old/Name", "Game-v1.10.nro"): 12, ("Old/Name", "Second.nro"): 3, ("gone/away", "x.nro"): 0})


if __name__ == "__main__":
    unittest.main()
