"""Регрессионные и сквозные тесты на вымышленных профилях."""
import io
import re
from concurrent.futures import ThreadPoolExecutor
import pytest
from app import create_app, ROOT
from model import grade, read_bank, variant

@pytest.fixture()
def app(tmp_path):
    a=create_app(tmp_path/"data.db")
    a.testing=True
    return a

@pytest.fixture()
def client(app):
    return app.test_client()

def send(c,action,**kw):
    c.get("/")
    with c.session_transaction() as s:
        mark=s["mark"]
    r=c.post("/",data=dict(action=action,mark=mark,**kw),follow_redirects=True)
    assert r.status_code==200
    return r.get_data(as_text=True)

def data(c):
    return c.get("/journal").json

def start(c,topic="Уравнения"):
    send(c,"банк")
    return send(c,"выдать",name="А",topic=topic)

def test_replay(client):
    page=send(client,"сравнить")
    d=data(client)
    assert [r["b"] for r in d["task"]]==[-1,-1,-.5,-1,-1,-1.5]
    assert [r["theta"] for r in d["series"]]==pytest.approx([.2069,-.5604],abs=.0001)
    assert "3x + 6 = x + 10" in page and "x + 6 = 8" in page
    assert len(d["attempt"])==4
    send(client,"сравнить")
    assert data(client)==d

def test_corrected(client):
    page=start(client)
    assert '2x + 4 = -8' in page
    token=re.search('name="token" value="([^"]+)',page)[1]
    send(client,"ответ",tid=1,token=token,raw="-2")
    before=data(client)
    send(client,"ответ",tid=1,token=token,raw="-2")
    assert before==data(client)
    send(client,"ответ",tid=1,token="исправление",raw="−6,0")
    d=data(client)
    assert [a["counted"] for a in d["attempt"]]==[1,0]
    assert [a["result"] for a in d["attempt"]]==[0,1]
    assert before["series"]==d["series"]

def test_bad_input(client):
    start(client)
    assert "минус шесть" in send(client,"ответ",tid=1,token="а",raw="минус шесть")
    assert not data(client)["attempt"]
    assert data(client)["series"][0]["theta"]==0

def test_hint(client):
    start(client)
    send(client,"подсказка",tid=1)
    send(client,"ответ",tid=1,token="а",raw="-6")
    send(client,"дальше",tid=1)
    d=data(client)
    assert d["task"][1]["theta"]==0 and d["attempt"][0]["counted"]==0
    assert d["task"][0]["hint"] is not None

def test_review(client):
    start(client)
    send(client,"спор",tid=1,token="а",raw="минус шесть")
    send(client,"дальше",tid=1)
    send(client,"верно",tid=1,reason=" ")
    d=data(client)
    assert d["attempt"][0]["result"] is None and len(d["task"])==1
    assert d["series"][0]["theta"]==0
    send(client,"верно",tid=1,reason="Запись словами однозначна")
    assert data(client)["series"][0]["theta"]>0
    d=data(client)
    send(client,"ошибка",tid=1,reason="Повтор")
    assert d==data(client)

def test_revision(client):
    start(client)
    b=(ROOT/"Банк.csv").read_bytes()
    send(client,"банк",csv=(io.BytesIO(b.replace(b";4",b";5")),"new.csv"))
    send(client,"выдать",name="Б",topic="Уравнения")
    d=data(client)
    assert [t["prompt"] for t in d["task"]]==["2x + 4 = -8","2x + 5 = -7"]
    assert [s["rev"] for s in d["series"]]==[1,2]
    send(client,"банк",csv=(io.BytesIO(b"bad"),"wrong.csv"))
    assert d==data(client)

def test_poly(client):
    start(client,"Многочлены")
    send(client,"ответ",tid=1,token="а",raw="2*x+6")
    send(client,"дальше",tid=1)
    send(client,"ответ",tid=2,token="б",raw="2*(x+4)")
    send(client,"дальше",tid=2)
    send(client,"ответ",tid=3,token="в",raw="(x+5)*(x+5)")
    send(client,"дальше",tid=3)
    send(client,"дальше",tid=1)
    d=data(client)
    assert len(d["task"])==3 and sum(a["result"] for a in d["attempt"])==3

def test_concurrent(app,client):
    start(client)
    def accept(i):
        with app.test_client() as c:
            send(c,"ответ",tid=1,token="общий",raw="-6")
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(accept,[0,1]))
    assert len(data(client)["attempt"])==1

def test_bank():
    for t,f,b,a in read_bank((ROOT/"Банк.csv").read_bytes()):
        for i in range(3):
            prompt,key=variant(f,a,i)
            assert grade(key,key,t)==1 and prompt

@pytest.mark.parametrize("given,key,expected",[
    ("1/2","0,5",1),("−6,0","-6",1),("0.333333","1/3",0),("1/0","1",None),
    ("(x-1)*(x+1)","x^2-1",1),("x²-1","x^2+1",0),("x/x","1",None),
    ("(x^2-1)/(x-1)","x+1",None),("2x","2*x",None),("x^5","x",None),
    ("(x^3)^2","x",None),("a+x","x",None),("(((1)))","1",1),
    ("("*7+"1"+")"*7,"1",None),("x +","x",None),("x^-1","1",None),
    ("1"*81,"1",None),("x + 1/2","(2*x+1)/2",1),("1 2","12",None)])
def test_parser(given,key,expected):
    assert grade(given,key,"Многочлены")==expected

