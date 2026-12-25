import hashlib
import json
import unittest

from ports import net
from tests.server import Server

DATA = bytes(range(251)) * 9000


class Flow(unittest.TestCase):
    """Читают подряд — держим одно соединение, а не открываем новое на каждый кусок."""
    DATA = bytes(range(256)) * 8192             # 2 МБ
    STEP = 64 << 10

    def far(self, *a, **k):
        far = net.Far(*a, **k)
        self.addCleanup(far.close)
        return far

    def all(self, far):
        return b"".join(far(at, self.STEP) for at in range(0, len(self.DATA), self.STEP))

    def test_reading_in_a_row_keeps_the_connection(self):
        with Server({"/a": self.DATA}) as s:
            self.assertEqual(self.all(self.far(s.url + "/a", len(self.DATA))), self.DATA)
            self.assertLessEqual(len(s.seen), 2)

    def test_jump_in_the_middle(self):
        with Server({"/a": self.DATA}) as s:
            far = self.far(s.url + "/a", len(self.DATA))
            for at, n in ((0, 1000), (1000, 1000), (2000, 500), (900000, 10), (900010, 10), (5, 5), (2500, 100)):
                self.assertEqual(far(at, n), self.DATA[at:at + n])

    def test_pieces_here_and_there_come_through_one_connection(self):
        with Server({"/a": self.DATA}) as s:
            far = self.far(s.url + "/a", len(self.DATA))
            for at in (0, 700000, 100, 1500000, 90000):
                self.assertEqual(far(at, 50), self.DATA[at:at + 50])
            self.assertEqual((len(s.seen), s.links), (5, 1))
            far.close()

    def test_connection_dropped_between_pieces(self):
        def tired(h):
            h.file(self.DATA)
            h.close_connection = True               # отдал и ушёл, не предупредив
        naps = []
        with Server({"/a": tired}) as s:
            far = self.far(s.url + "/a", len(self.DATA), pause=naps.append)
            for at in (0, 700000, 100):
                self.assertEqual(far(at, 50), self.DATA[at:at + 50])
        self.assertEqual(naps, [])

    def test_break_in_the_flow(self):
        def shaky(h, n=[0]):
            n[0] += 1
            h.file(self.DATA, cut=300000 if n[0] < 5 else None)
        with Server({"/a": shaky}) as s:
            self.assertEqual(self.all(self.far(s.url + "/a", len(self.DATA), pause=lambda n: None)), self.DATA)


class ReadFar(unittest.TestCase):
    def far(self, *a, **k):
        far = net.Far(*a, **k)
        self.addCleanup(far.close)
        return far

    def test_reads_a_piece(self):
        with Server({"/f": DATA}) as s:
            self.assertEqual(self.far(s.url + "/f", len(DATA))(1000, 50), DATA[1000:1050])

    def test_goes_through_the_redirect_once(self):
        with Server({"/f": lambda r: r.to("/real"), "/real": DATA}) as s:
            far = self.far(s.url + "/f", len(DATA))
            far(0, 10)
            far(10, 10)
            self.assertEqual([p for p, _ in s.seen], ["/f", "/real", "/real"])

    def test_never_sends_the_token(self):
        with Server({"/f": DATA}) as s:
            self.far(s.url + "/f", len(DATA))(0, 10)
            net.digest(s.url + "/f", len(DATA))
            for _, headers in s.seen:
                self.assertNotIn("authorization", {k.lower() for k in headers})

    def test_missing_file(self):
        with Server({}) as s:
            with self.assertRaises(net.Gone):
                self.far(s.url + "/f", 10)(0, 10)

    def test_server_without_ranges_is_refused(self):
        with Server({"/f": lambda r: r.send(200, DATA)}) as s:
            with self.assertRaises(net.Refused):
                self.far(s.url + "/f", len(DATA))(1000, 50)

    def test_tries_again_after_a_break(self):
        turns = []

        def shaky(r):
            turns.append(1)
            r.file(DATA, cut=7 if len(turns) == 1 else None)
        with Server({"/f": shaky}) as s:
            self.assertEqual(self.far(s.url + "/f", len(DATA), pause=lambda n: None)(100, 50), DATA[100:150])


class Digest(unittest.TestCase):
    def test_counts_the_sum(self):
        with Server({"/f": DATA}) as s:
            self.assertEqual(net.digest(s.url + "/f", len(DATA)), hashlib.sha256(DATA).hexdigest())

    def test_goes_on_from_where_it_broke(self):
        turns = []

        def shaky(r):
            turns.append(r.headers.get("Range"))
            r.file(DATA, cut=600000 if len(turns) < 3 else None)
        with Server({"/f": shaky}) as s:
            self.assertEqual(net.digest(s.url + "/f", len(DATA), pause=lambda n: None), hashlib.sha256(DATA).hexdigest())
        self.assertEqual(turns, [None, "bytes=600000-", "bytes=1200000-"])

    def test_other_size_means_another_file(self):
        with Server({"/f": DATA}) as s:
            with self.assertRaises(net.Refused):
                net.digest(s.url + "/f", len(DATA) - 1, pause=lambda n: None)


class Api(unittest.TestCase):
    def api(self, s, **k):
        self.slept = []
        return net.Api("secret", s.url, pause=self.slept.append, clock=lambda: 1000, **k)

    def test_asks_with_the_token(self):
        with Server({"/repos/a/b": lambda r: r.send(200, b'{"id": 5}')}) as s:
            self.assertEqual(self.api(s).get("/repos/a/b"), {"id": 5})
            self.assertEqual(s.seen[0][1]["Authorization"], "Bearer secret")

    def test_key_not_accepted_is_not_a_refusal(self):
        """Неверный ключ — не отказ на один вопрос: дальше спрашивать незачем, и глотать его, как отказ, никто не должен."""
        with Server({"/x": lambda r: r.send(401, b'{"message": "Bad credentials"}')}) as s:
            with self.assertRaises(net.NoKey) as e:
                self.api(s).get("/x")
            self.assertEqual(len(s.seen), 1)
        self.assertNotIsInstance(e.exception, net.Refused)

    def test_without_a_key_nothing_is_asked(self):
        with Server({"/x": b"[1]"}) as s:
            with self.assertRaises(net.NoKey):
                net.Api("", s.url).get("/x")
            self.assertEqual(s.seen, [])

    def test_nothing_there(self):
        with Server({}) as s:
            self.assertIsNone(self.api(s).get("/repos/a/b"))

    def test_waits_for_the_limit_to_come_back(self):
        turns = []

        def limited(r):
            turns.append(1)
            if len(turns) == 1:
                return r.send(403, b"{}", X_RateLimit_Remaining=0, X_RateLimit_Reset=1090)
            r.send(200, b"[1]")
        with Server({"/x": limited}) as s:
            self.assertEqual(self.api(s).get("/x"), [1])
        self.assertEqual(self.slept, [91])

    def test_waits_as_long_as_told(self):
        turns = []

        def slow(r):
            turns.append(1)
            r.send(429, b"{}", Retry_After=7) if len(turns) == 1 else r.send(200, b"[1]")
        with Server({"/x": slow}) as s:
            self.api(s).get("/x")
        self.assertEqual(self.slept, [7])

    def test_does_not_wait_longer_than_allowed(self):
        with Server({"/x": lambda r: r.send(403, b"{}", X_RateLimit_Remaining=0, X_RateLimit_Reset=9000)}) as s:
            with self.assertRaises(net.Limited):
                self.api(s, patience=60).get("/x")

    def test_graphql_answer(self):
        def answer(r):
            q = json.loads(r.body)
            r.send(200, json.dumps({"data": {"got": q["variables"]["n"]}}).encode())
        with Server({"/graphql": answer}) as s:
            self.assertEqual(self.api(s).graphql("query($n:Int){x}", n=3), {"got": 3})

    def test_graphql_part_of_the_answer_is_kept_when_one_repository_is_gone(self):
        body = json.dumps({"data": {"a": 1, "b": None}, "errors": [{"type": "NOT_FOUND", "path": ["b"]}]}).encode()
        with Server({"/graphql": lambda r: r.send(200, body)}) as s:
            self.assertEqual(self.api(s).graphql("x"), {"a": 1, "b": None})

    def test_graphql_answer_broken_off_is_not_an_answer(self):
        """Вопрос слишком велик: GitHub отвечает на начало, а дальше ставит пустые места. Принять их — счесть живые репозитории удалёнными."""
        body = json.dumps({"data": {"a": 1, "b": None}, "errors": [{"type": "NOT_FOUND", "path": ["c"]}, {"type": "RESOURCE_LIMITS_EXCEEDED", "path": ["b"], "message": "Resource limits for this query exceeded."}]}).encode()
        with Server({"/graphql": lambda r: r.send(200, body)}) as s:
            with self.assertRaises(net.Heavy):
                self.api(s).graphql("x")

    def test_graphql_waits_for_the_limit_too(self):
        """О кончившемся лимите GraphQL говорит ответом 200: в действиях GitHub он всего тысяча вопросов в час."""
        spent = json.dumps({"errors": [{"type": "RATE_LIMITED", "message": "API rate limit exceeded for site ID installation."}]}).encode()
        for told, nap in (({"X_RateLimit_Remaining": 0, "X_RateLimit_Reset": 1090}, 91), ({"Retry_After": 7}, 7), ({}, 60)):
            turns = []

            def limited(r):
                turns.append(1)
                r.send(200, spent, **told) if len(turns) == 1 else r.send(200, b'{"data": {"a": 1}}')
            with self.subTest(told), Server({"/graphql": limited}) as s:
                self.assertEqual(self.api(s).graphql("x"), {"a": 1})
                self.assertEqual(self.slept, [nap])

    def test_graphql_does_not_wait_longer_than_allowed(self):
        spent = json.dumps({"errors": [{"type": "RATE_LIMITED", "message": "API rate limit exceeded"}]}).encode()
        with Server({"/graphql": lambda r: r.send(200, spent, X_RateLimit_Remaining=0, X_RateLimit_Reset=9000)}) as s:
            with self.assertRaises(net.Limited):
                self.api(s, patience=60).graphql("x")

    def test_graphql_question_github_has_no_time_for(self):
        """На ответ у GitHub десять секунд. Не уложился два раза подряд — вопрос велик: спросить надо о меньшем, а не о том же ещё пять раз."""
        with Server({"/graphql": lambda r: r.send(502, b"<html>")}) as s:
            with self.assertRaises(net.Heavy):
                self.api(s).graphql("x")
            self.assertEqual(len(s.seen), 2)

    def test_graphql_one_stumble_is_not_a_reason(self):
        turns = []

        def stumble(r):
            turns.append(1)
            r.send(502, b"<html>") if len(turns) == 1 else r.send(200, b'{"data": {"a": 1}}')
        with Server({"/graphql": stumble}) as s:
            self.assertEqual(self.api(s).graphql("x"), {"a": 1})

    def test_graphql_refusal_is_an_error(self):
        body = json.dumps({"errors": [{"message": "bad"}]}).encode()
        with Server({"/graphql": lambda r: r.send(200, body)}) as s:
            with self.assertRaises(net.Refused):
                self.api(s).graphql("x")


if __name__ == "__main__":
    unittest.main()
