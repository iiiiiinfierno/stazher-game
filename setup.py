# Creates the shared friends base for the game in the Google account signed in to Cloud Shell.
# Run: curl -fsSL https://iiiiiinfierno.github.io/stazher-game/setup.py | python3 -
# Makes one new free project. Never touches other projects, billing or paid plans. Safe to run again.
import json, random, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

RULES = "https://raw.githubusercontent.com/iiiiiinfierno/stazher-game/main/firebase-rules.json"
LABEL = "stazher-game"
FB = "https://firebase.googleapis.com/v1beta1/"
DB = "https://firebasedatabase.googleapis.com/v1beta/"

def say(*a): print(*a, flush=True)
def stop(*a):
    say("\n--- СТОП ---"); say(*a); say("Пришлите скриншот этого окна в чат."); sys.exit(1)
def sh(*a):
    r = subprocess.run(["gcloud", *a, "--quiet"], capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()
def token():
    c, o, e = sh("auth", "print-access-token")
    if c or not o: stop("Google не дал доступ. Нажмите Authorize в окне и запустите команду ещё раз.\n" + e[-300:])
    return o
def call(m, url, body=None, project=None, auth=True, tries=9):
    for n in range(tries):
        h = {"Content-Type": "application/json"}
        if auth: h["Authorization"] = "Bearer " + TOKEN
        if project: h["x-goog-user-project"] = project
        q = urllib.request.Request(url, method=m, headers=h, data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(q, timeout=60) as r: return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            t = e.read().decode("utf-8", "replace"); code = e.code
        except Exception as e: t, code = str(e), 0
        # a service that was switched on a moment ago needs some time to answer
        fresh = "SERVICE_DISABLED" in t or "has not been used" in t or "USER_PROJECT_DENIED" in t
        if n < tries - 1 and auth and (code in (0, 429, 500, 502, 503) or fresh): time.sleep(8); continue
        return code, t
def wait(r, project, what):
    code, op = r
    if code != 200: return code, op
    for _ in range(60):
        if not isinstance(op, dict) or op.get("done") or "name" not in op: break
        time.sleep(3); code, op = call("GET", FB + op["name"], project=project)
        if code != 200: return code, op
    if isinstance(op, dict) and op.get("error"): return 400, json.dumps(op["error"])
    return 200, op

say("1/6 Создаю проект"); TOKEN = token()
c, o, e = sh("projects", "list", "--filter=labels.app=" + LABEL + " AND lifecycleState=ACTIVE", "--format=value(projectId)")
P = o.split()[0] if not c and o else ""
if not P:
    P = "stazher-game-" + "".join(random.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(5))
    c, o, e = sh("projects", "create", P, "--name=stazher", "--labels=app=" + LABEL)
    if c:
        if "terms of service" in e.lower(): stop("Google просит принять условия. Откройте https://console.cloud.google.com , прочитайте и примите их, потом запустите команду ещё раз.")
        stop("Проект не создался:\n" + e[-600:])
say("    ", P)

say("2/6 Включаю нужные службы (около минуты)")
c, o, e = sh("services", "enable", "firebase.googleapis.com", "firebasedatabase.googleapis.com", "identitytoolkit.googleapis.com", "--project=" + P)
if c: stop("Службы не включились:\n" + e[-600:])

say("3/6 Подключаю Firebase")
code, r = call("GET", FB + "projects/" + P, project=P)
if code != 200:
    code, r = call("POST", FB + "projects/" + P + ":addFirebase", {}, project=P)
    if code == 403: code, r = call("POST", FB + "projects/" + P + ":addFirebase", {})
    code, r = wait((code, r), P, "firebase")
    if code != 200:
        if code == 403 or "terms" in str(r).lower():
            stop("Нужно один раз принять условия Firebase:\n1. На странице Firebase нажмите карточку Get started (создать проект).\n2. Внизу выберите добавление Firebase в проект Google Cloud и проект " + P + ".\n3. Прочитайте и примите условия, дойдите до конца.\n4. Запустите команду ещё раз.\n" + str(r)[:300])
        stop("Firebase не подключился:\n" + str(r)[:600])

say("4/6 Создаю базу")
name = P + "-default-rtdb"; URL = ""
def find():
    code, r = call("GET", DB + "projects/" + P + "/locations/-/instances", project=P)
    L = r.get("instances", []) if code == 200 and r else []
    return L[0]["databaseUrl"] if L else ""
URL = find()
if not URL:
    code, r = call("POST", DB + "projects/" + P + "/locations/europe-west1/instances?databaseId=" + name, {"type": "DEFAULT_DATABASE"}, project=P)
    URL = r["databaseUrl"] if code == 200 else find()
    if not URL: stop("База не создалась:\n" + str(r)[:600])
URL = URL.rstrip("/")
rules = json.loads(urllib.request.urlopen(RULES, timeout=60).read())
for n in range(6):
    code, r = call("PUT", URL + "/.settings/rules.json", rules)
    if code == 200: break
    time.sleep(6)
if code != 200: stop("Правила не сохранились (код " + str(code) + "):\n" + str(r)[:400] + "\nБаза: " + URL)

say("5/6 Включаю вход для игроков")
code, r = call("GET", FB + "projects/" + P + "/webApps", project=P)
apps = r.get("apps", []) if code == 200 and r else []
if not apps:
    code, r = wait(call("POST", FB + "projects/" + P + "/webApps", {"displayName": "stazher"}, project=P), P, "app")
    if code != 200: stop("Веб-приложение не создалось:\n" + str(r)[:600])
    if "response" not in r: stop("Google отвечает слишком долго. Подождите минуту и запустите команду ещё раз.")
    apps = [r["response"]]
APP = apps[0]["appId"]
code, r = call("GET", FB + "projects/-/webApps/" + APP + "/config", project=P)
if code != 200 or not r.get("apiKey"): stop("Ключ не получен:\n" + str(r)[:600])
KEY = r["apiKey"]
code, r = wait(call("POST", "https://firebase.googleapis.com/v1alpha/firebase:provisionFirebaseApp", {"appNamespace": APP, "parent": "projects/" + P, "firebaseAuthInput": {"anonymousAuthProviderMode": "PROVIDER_ENABLED"}, "webInput": {}}, project=P), P, "auth")
auth_note = "" if code == 200 else str(r)[:400]

say("6/6 Проверяю")
IT = "https://identitytoolkit.googleapis.com/v1/accounts:"
ok = False
for n in range(8):
    code, u = call("POST", IT + "signUp?key=" + KEY, {"returnSecureToken": True}, auth=False)
    if code == 200: ok = True; break
    time.sleep(6)
if not ok:
    stop("Почти готово, не включился только вход для игроков.\nОткройте https://console.firebase.google.com/project/" + P + "/authentication/providers\nНажмите Get started, выберите Anonymous, включите и сохраните. Потом запустите команду ещё раз.\n" + (auth_note or str(u)[:300]))
room = URL + "/lobby/TESTTEST"; q = "?auth=" + u["idToken"]; me = room + "/" + u["localId"] + ".json"
row = {"i": "test00", "n": "test", "a": "0.0", "x": 1, "l": 0, "w": 1, "t": int(time.time() * 1000)}
w, _ = call("PUT", me + q, row, auth=False)
g, got = call("GET", room + ".json" + q, auth=False)
d, _ = call("DELETE", me + q, auth=False)
no, _ = call("GET", room + ".json", auth=False)
bad, _ = call("PUT", room + "/someone.json" + q, row, auth=False)
call("POST", IT + "delete?key=" + KEY, {"idToken": u["idToken"]}, auth=False)
if (w, g, d) != (200, 200, 200) or u["localId"] not in (got or {}) or no == 200 or bad == 200:
    stop("Проверка не прошла:", w, g, d, no, bad, "\nБаза:", URL)
say("\n========== ГОТОВО ==========\nСкопируйте в чат эти две строки:\n")
say("apiKey: " + KEY); say("databaseURL: " + URL); say("\n============================")
