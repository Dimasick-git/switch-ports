"""Что GitHub знает о репозитории: описание, лицензия, выпуски и их файлы. Спрашиваем пачками."""
import json
import re

from ports import net, pick

CARD = """fragment Card on Repository { nameWithOwner description homepageUrl stargazerCount isArchived isFork isPrivate isLocked isDisabled hasIssuesEnabled isBlankIssuesEnabled issueTemplates { filename } createdAt licenseInfo { spdxId } parent { nameWithOwner }
repositoryTopics(first: 20) { nodes { topic { name } } } readme: object(expression: "HEAD:README.md") { ... on Blob { text } }
releases(first: 12, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { tagName name isDraft isPrerelease publishedAt description
releaseAssets(first: 60) { nodes { name size digest downloadUrl updatedAt } } } } }"""


def read(api, names, step=15):
    """{имя строчными: всё о репозитории}. Удалённых и закрытых в ответе нет."""
    return _ask(api, names, step, CARD, _card)


def glance(api, names, step=100):
    """{имя строчными: {repo, about, topics}} — чтобы по словам отсеять заведомо чужое, не спрашивая обо всём."""
    return _ask(api, names, step, "fragment Card on Repository { nameWithOwner description isPrivate repositoryTopics(first: 20) { nodes { topic { name } } } }",
                lambda r: {"repo": r["nameWithOwner"], "about": (r["description"] or "").strip(), "topics": [t["topic"]["name"] for t in r["repositoryTopics"]["nodes"]]})


def with_files(api, names, step=40, ours=pick.named):
    """Те из репозиториев, в чьих выпусках есть файл, названный для Switch."""
    got = _ask(api, names, step, "fragment Card on Repository { nameWithOwner isPrivate releases(first: 6, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { isDraft releaseAssets(first: 60) { nodes { name } } } } }",
               lambda r: (r["nameWithOwner"], ours([a["name"] for one in r["releases"]["nodes"] if not one["isDraft"] for a in one["releaseAssets"]["nodes"]])))
    return sorted(name for name, yes in got.values() if yes)


def perhaps(api, names):
    """Те, чьи выпуски стоит вскрыть: среди файлов есть такой, что может оказаться портом."""
    return with_files(api, names, ours=lambda names: pick.switch_files(names) or pick.packages(names) or pick.closed_files(names))


def downloads(api, files, step=50):
    """{(репозиторий, файл): сколько раз его скачали} вместе с прежними выпусками: от версии к версии в имени файла меняются только цифры."""
    def plain(name):
        return re.sub(r"\d+", "0", name.lower())
    got = _ask(api, sorted({repo for repo, _ in files}), step, "fragment Card on Repository { nameWithOwner isPrivate releases(first: 10, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { releaseAssets(first: 60) { nodes { name downloadCount } } } } }",
               lambda r: [(plain(a["name"]), a["downloadCount"]) for one in r["releases"]["nodes"] for a in one["releaseAssets"]["nodes"]])
    return {(repo, file): sum(n for name, n in got.get(repo.lower(), []) if name == plain(file)) for repo, file in files}


def _ask(api, names, step, card, take):
    out, names = {}, [n for n in names if re.fullmatch(r"[\w-]+/[\w.-]+", n)]
    todo = [names[i:i + step] for i in range(0, len(names), step)]
    while todo:
        part = todo.pop(0)
        ask = " ".join("r%d: repository(owner: %s, name: %s) { ...Card }" % (k, *map(json.dumps, n.split("/"))) for k, n in enumerate(part))
        try:
            got = api.graphql("query { %s } %s" % (ask, card))
        except net.Heavy:
            if len(part) < 2:
                raise
            todo[:0] = [part[:len(part) // 2], part[len(part) // 2:]]
            continue
        out.update((n.lower(), take(got["r%d" % k])) for k, n in enumerate(part) if got.get("r%d" % k) and not got["r%d" % k]["isPrivate"])
    return out


def _reports(r):
    """(принимает ли автор сообщения об ошибках, через какой шаблон): без шаблона — пустое сообщение, и свой текст в него вписать можно всегда."""
    if not r["hasIssuesEnabled"] or r["isArchived"] or r["isLocked"] or r["isDisabled"]:
        return False, ""
    if r["isBlankIssuesEnabled"]:
        return True, ""
    names = [t["filename"] for t in r["issueTemplates"] or [] if t["filename"] != "config.yml"]
    names.sort(key=lambda n: (not n.endswith(".md"), not re.search(r"bug|crash|issue|problem|report", n, re.I)))      # форма .yml своего текста не примет
    return bool(names), names[0] if names else ""


def _card(r):
    issues, template = _reports(r)
    return {
        "repo": r["nameWithOwner"], "about": (r["description"] or "").strip(), "license": (r["licenseInfo"] or {}).get("spdxId") or "", "stars": r["stargazerCount"], "archived": r["isArchived"], "issues": issues, "template": template,
        "fork": r["isFork"], "parent": (r["parent"] or {}).get("nameWithOwner") or "", "topics": [t["topic"]["name"] for t in r["repositoryTopics"]["nodes"]], "home": r["homepageUrl"] or "",
        "created": r["createdAt"], "readme": (r["readme"] or {}).get("text") or "",
        "releases": [{"tag": x["tagName"], "name": x["name"] or "", "date": x["publishedAt"] or "", "pre": x["isPrerelease"], "draft": x["isDraft"], "notes": x["description"] or "",
                      "files": [{"name": a["name"], "size": a["size"], "digest": a["digest"], "url": a["downloadUrl"], "updated": a["updatedAt"]} for a in x["releaseAssets"]["nodes"]]} for x in r["releases"]["nodes"]],
    }
