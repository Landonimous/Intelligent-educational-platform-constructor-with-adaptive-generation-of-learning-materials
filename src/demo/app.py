"""Лабораторный стенд для синтетических профилей на одном компьютере."""
import csv
import json
import secrets
import sqlite3
import tempfile
import time
from pathlib import Path
from statistics import median
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for, Response
from model import FORMS, grade, probability, read_bank, variant

ROOT = Path(__file__).resolve().parent
PEOPLE = ("А","Б","В")
SCHEMA = """
CREATE TABLE IF NOT EXISTS bank(rev INTEGER, topic TEXT, form TEXT, b REAL, a INTEGER,
    PRIMARY KEY (rev,topic,form));
CREATE TABLE IF NOT EXISTS series(id INTEGER PRIMARY KEY, rev INTEGER, name TEXT, topic TEXT,
    theta REAL DEFAULT 0, UNIQUE(name,topic));
CREATE TABLE IF NOT EXISTS task(id INTEGER PRIMARY KEY, sid INTEGER, n INTEGER, form TEXT,
    b REAL, theta REAL, p REAL, prompt TEXT, answer TEXT, issued REAL, hint REAL, UNIQUE(sid,n));
CREATE TABLE IF NOT EXISTS attempt(id INTEGER PRIMARY KEY, task INTEGER, token TEXT UNIQUE,
    raw TEXT, result INTEGER, dt REAL, reason TEXT, counted INTEGER DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS once_only ON attempt(task) WHERE counted=1;
CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY, at REAL, kind TEXT, sid INTEGER,
    task INTEGER, aid INTEGER, detail TEXT);
"""
def one(db, query, *args):
    return db.execute(query,args).fetchone()

def log(db, kind, sid=None, task=None, aid=None, detail=""):
    db.execute("INSERT INTO event(at,kind,sid,task,aid,detail) VALUES (?,?,?,?,?,?)",
               (time.time(),kind,sid,task,aid,detail))

def publish(db, data):
    rows = read_bank(data)
    rev = one(db,"SELECT coalesce(max(rev),0)+1 FROM bank")[0]
    db.executemany("INSERT INTO bank VALUES (?,?,?,?,?)",[(rev,*r) for r in rows])
    log(db,"Банк загружен",detail=f"Версия {rev}")
    return rev

def issue(db, sid):
    s = one(db,"SELECT * FROM series WHERE id=?",sid)
    n = one(db,"SELECT count(*) FROM task WHERE sid=?",sid)[0]
    if n>=3:
        return
    theta = s["theta"]
    candidates = db.execute("SELECT * FROM bank WHERE rev=? AND topic=?",(s["rev"],s["topic"]))
    row = min(candidates,key=lambda r:(round(abs(probability(theta,r["b"])-.7),12),r["b"]))
    b = row["b"]
    prompt, answer = variant(row["form"],row["a"],n)
    tid = db.execute("INSERT INTO task(sid,n,form,b,theta,p,prompt,answer,issued) VALUES (?,?,?,?,?,?,?,?,?)",
         (sid,n+1,row["form"],b,theta,probability(theta,b),prompt,answer,time.time())).lastrowid
    log(db,"Выдан вариант",sid,tid,detail=prompt)
    return tid

def assign(db, name, topic):
    rev = one(db,"SELECT max(rev) FROM bank")[0]
    if not rev or name not in PEOPLE or topic not in FORMS:
        raise ValueError("Сначала загрузите банк и выберите профиль.")
    if one(db,"SELECT id FROM series WHERE name=? AND topic=?",name,topic):
        raise ValueError("Эта серия уже назначена. Откройте её в таблице.")
    sid=db.execute("INSERT INTO series(rev,name,topic) VALUES (?,?,?)",(rev,name,topic)).lastrowid
    log(db,"Назначена серия",sid,detail=f"{name} · {topic} · версия {rev}")
    issue(db,sid)
    return sid

def current(db,sid):
    return one(db,"SELECT * FROM task WHERE sid=? ORDER BY n DESC LIMIT 1",sid)

def finish(db, t, aid, result, reason):
    sid,tid=t["sid"],t["id"]
    first = one(db,"SELECT min(id) FROM attempt WHERE task=?",tid)[0]==aid
    counted = int(first and t["hint"] is None)
    db.execute("UPDATE attempt SET result=?,reason=?,counted=? WHERE id=?",(result,reason,counted,aid))
    info=reason
    if counted:
        new=t["theta"]+.4*(result-t["p"])
        db.execute("UPDATE series SET theta=? WHERE id=?",(new,sid))
        info+=f" · уровень {new:.6f}"
    log(db,"Верно" if result else "Ошибка",sid,tid,aid,info)

def act(db, tid, action, raw="", token="", reason=""):
    t=one(db,"SELECT * FROM task WHERE id=?",tid)
    if not t:
        raise ValueError("Вариант не найден.")
    sid=t["sid"]
    if current(db,sid)["id"]!=tid:
        return sid,"Этот вариант уже закрыт."
    last=one(db,"SELECT * FROM attempt WHERE task=? ORDER BY id DESC LIMIT 1",tid)
    if last and last["result"] is None:
        if action in ("верно","ошибка") and 0<len(reason.strip())<=150:
            finish(db,t,last["id"],int(action=="верно"),"Репетитор · "+reason)
            return sid,"Разбор сохранён."
        return sid,"Ответ на разборе. Укажите решение и обоснование в кабинете."
    if action=="дальше" and last and t["n"]<3:
        issue(db,sid)
        return sid,"Следующая задача подобрана по профилю."
    if action=="подсказка":
        if t["hint"] is None:
            db.execute("UPDATE task SET hint=? WHERE id=?",(time.time(),tid))
            log(db,"Открыта подсказка",sid,tid)
        return sid,"Подсказка открыта."
    if action not in ("ответ","спор") or not token or len(token)>64:
        return sid,"Изменений нет."
    if one(db,"SELECT id FROM attempt WHERE token=?",token):
        return sid,"Этот ответ уже сохранён."
    if not raw.strip() or len(raw)>80:
        return sid,"Введите от 1 до 80 символов."
    topic=one(db,"SELECT topic FROM series WHERE id=?",sid)[0]
    dt=time.time()-t["issued"]
    result=grade(raw,t["answer"],topic) if action=="ответ" else None
    if result is None and action=="ответ":
        log(db,"Требуется исправить запись",sid,tid,detail=raw)
        return sid,"Проверьте запись или передайте её на разбор. Попытка не засчитана."
    aid=db.execute("INSERT INTO attempt(task,token,raw,dt) VALUES (?,?,?,?)",(tid,token,raw,dt)).lastrowid
    log(db,"Ответ принят" if action=="ответ" else "Запрошен разбор",sid,tid,aid,raw)
    if result is None:
        return sid,"До решения репетитора уровень сохранён."
    finish(db,t,aid,result,"Автоматическая проверка")
    return sid,"Верно." if result else "Ошибка. Проверьте вычисления и попробуйте ещё раз."

def replay(db):
    if one(db,"SELECT count(*) FROM series")[0]:
        raise ValueError("Для сравнения нужен новый сеанс без назначений.")
    publish(db,(ROOT/"Банк.csv").read_bytes())
    for name,answers in (("А",("−6,0","-2")),("Б",("-2","0"))):
        sid=assign(db,name,"Уравнения")
        for raw in answers:
            tid=current(db,sid)["id"]
            act(db,tid,"ответ",raw,secrets.token_hex())
            act(db,tid,"дальше")
    log(db,"Завершено сравнение двух траекторий")

def dashboard(db):
    rows=[]
    for s in db.execute("SELECT * FROM series ORDER BY id"):
        attempts=db.execute("""SELECT a.* FROM attempt a JOIN task t ON t.id=a.task
            WHERE t.sid=? AND counted=1 ORDER BY t.n""",(s["id"],)).fetchall()
        dts=[a["dt"] for a in attempts]
        wrong=sum(1-a["result"] for a in attempts)
        t=current(db,s["id"])
        pending=one(db,"SELECT * FROM attempt WHERE task=? AND result IS NULL",t["id"])
        rows.append(dict(s=s,t=t,pending=pending,n=len(dts),wrong=wrong,
                     dt=median(dts) if dts else None,times=dts))
    return rows

def create_app(path):
    app=Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_hex(),MAX_CONTENT_LENGTH=32768,
                      TRUSTED_HOSTS=["127.0.0.1","localhost"],SESSION_COOKIE_SAMESITE="Strict")
    con=sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.close()

    @app.before_request
    def connect():
        session.setdefault("mark",secrets.token_hex())
        if request.method=="POST" and request.form.get("mark")!=session["mark"]:
            abort(400)
        g.db=sqlite3.connect(path)
        g.db.row_factory=sqlite3.Row

    @app.teardown_request
    def close(error):
        if "db" in g:
            g.db.close()

    @app.template_filter("num")
    def num(x,digits=2):
        return f"{x:.{digits}f}".replace(".",",").replace("-","−")

    @app.get("/")
    def home():
        db=g.db
        sid=request.args.get("s",type=int)
        s=one(db,"SELECT * FROM series WHERE id=?",sid)
        t=current(db,sid)
        history=db.execute("""SELECT t.n,t.prompt,t.b,t.hint,a.* FROM task t LEFT JOIN attempt a
            ON t.id=a.task WHERE t.sid=? ORDER BY t.n,a.id""",(sid,)).fetchall()
        latest=[a for a in history if t and a["n"]==t["n"] and a["id"]]
        bank=db.execute("SELECT * FROM bank WHERE rev=(SELECT max(rev) FROM bank)").fetchall()
        viewer={k:v for k,v in dict(t).items() if k!="answer"} if t else {}
        return render_template("index.html",items=dashboard(db),people=PEOPLE,topics=FORMS,
            bank=bank,s=s,t=viewer,history=history,latest=latest,token=secrets.token_hex(),
            raw=session.pop("raw",""),mark=session["mark"])

    @app.post("/")
    def submit():
        f=request.form
        action=f.get("action")
        db=g.db
        sid=None
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if action=="банк":
                    file=request.files.get("csv")
                    publish(db,file.read() if file and file.filename else (ROOT/"Банк.csv").read_bytes())
                    msg="Загружена новая версия банка."
                elif action=="выдать":
                    sid=assign(db,f.get("name"),f.get("topic"))
                    msg="Выдана первая задача из 3."
                elif action=="сравнить":
                    replay(db)
                    msg="Сравнение выполнено. Для обеих траекторий взяты заданные ответы."
                else:
                    raw=f.get("raw","")
                    sid,msg=act(db,f.get("tid",type=int),action,raw,f.get("token",""),f.get("reason",""))
                    if msg.startswith("Проверьте"):
                        session["raw"]=raw[:80]
                    if action in ("верно","ошибка"):
                        sid=None
        except (ValueError,csv.Error) as e:
            flash(str(e) if not isinstance(e,(UnicodeError,csv.Error)) else "Проверьте файл и кодировку UTF-8.")
            return redirect(url_for("home"))
        flash(msg)
        return redirect(url_for("home",s=sid))

    @app.get("/journal")
    def export():
        data={tab:[dict(x) for x in g.db.execute("SELECT * FROM "+tab)]
              for tab in ("bank","series","task","attempt","event")}
        for x in data["attempt"]:
            x.pop("token")
        return Response(json.dumps(data,ensure_ascii=False,indent=2),mimetype="application/json",
                        headers={"Content-Disposition":"attachment; filename=journal.json"})
    return app

if __name__=="__main__":
    from werkzeug.serving import make_server
    import webbrowser
    with tempfile.TemporaryDirectory() as d:
        server=make_server("127.0.0.1",0,create_app(Path(d)/"demo.db"))
        address=f"http://127.0.0.1:{server.server_port}/"
        print("Учебный стенд.",address,"Для завершения нажмите Ctrl+C.")
        webbrowser.open(address)
        server.serve_forever()

