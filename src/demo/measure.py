"""Последовательный замер 2 локальных операций. Не является нагрузочным испытанием."""
from app import *
import csv, platform
from time import perf_counter_ns
from statistics import median
from math import ceil
from importlib.metadata import version

def trial(db, i):
    topic=("Уравнения","Многочлены")[i%2]
    answer=("-6","2*x+6")[i%2]
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO series(name,topic,rev) VALUES (?,?,1)",(str(i),topic))
        sid=one(db,"SELECT last_insert_rowid()")[0]
    start=perf_counter_ns()
    with db:
        db.execute("BEGIN IMMEDIATE")
        tid=issue(db,sid)
    middle=perf_counter_ns()
    with db:
        db.execute("BEGIN IMMEDIATE")
        act(db,tid,"ответ",answer,str(i))
    end=perf_counter_ns()
    ok=one(db,"SELECT result,counted FROM attempt WHERE task=?",tid)
    assert tuple(ok)==(1,1)
    return (topic,(middle-start)/1e6,(end-middle)/1e6)

def main():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"times.db"
        create_app(path)
        db=sqlite3.connect(path)
        db.row_factory=sqlite3.Row
        with db:
            publish(db,(ROOT/"Банк.csv").read_bytes())
        for i in range(-20,0):
            trial(db,i)
        rows=[trial(db,i) for i in range(200)]
        db.close()
    with (ROOT/"Время.csv").open("w",encoding="utf-8-sig",newline="") as out:
        w=csv.writer(out,delimiter=";")
        w.writerow(["Номер","Тема","Выдача, мс","Проверка, мс"])
        for i,row in enumerate(rows):
            w.writerow([i+1,row[0],*(f"{v:.6f}".replace(".",",") for v in row[1:])])
    print("Python",platform.python_version(),platform.system(),platform.release(),"SQLite",sqlite3.sqlite_version,"SymPy",version("sympy"))
    for j,k in enumerate(("Выдача","Проверка"),1):
        times=sorted(row[j] for row in rows)
        print(k,"мс. Медиана",median(times),"95-й процентиль",times[ceil(.95*len(times))-1])
if __name__=="__main__":
    main()
