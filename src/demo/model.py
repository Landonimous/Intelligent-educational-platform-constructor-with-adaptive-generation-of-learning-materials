"""Детерминированные варианты, разбор ограниченной грамматики и подбор."""
import csv
import io
import re
from math import exp
from sympy import Poly, Rational, Symbol
X = Symbol("x")
FORMS = {"Уравнения": ("сумма","коэффициент","перенос"),
         "Многочлены": ("подобные","скобки","квадрат")}

def read_bank(data):
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig")), delimiter=";"))
    if not rows or rows[0] != ["Тема","Форма","Трудность","Параметр"]:
        raise ValueError("Нужны 4 столбца как в файле «Банк.csv».")
    items = {}
    for row in rows[1:]:
        if not row:
            continue
        if len(row) != 4:
            raise ValueError("В строке должно быть 4 поля.")
        t, f, b, a = row
        if t not in FORMS or f not in FORMS[t] or (t,f) in items:
            raise ValueError("Неизвестная или повторная форма.")
        if not re.fullmatch(r"[2-9]", a) or not re.fullmatch(r"-?[0-2]([.,][05])?", b):
            raise ValueError("Параметр от 2 до 9. Трудность от −2,5 до 2,5 с шагом 0,5.")
        items[t,f] = (float(b.replace(",", ".")), int(a))
    for t in FORMS:
        bs = [items.get((t,f), (None,))[0] for f in FORMS[t]]
        if None in bs or not bs[0] < bs[1] < bs[2]:
            raise ValueError("Для каждой темы нужны 3 формы по возрастанию трудности.")
    return [(t,f,*items[t,f]) for t in FORMS for f in FORMS[t]]

def probability(theta, b):
    return 1/(1+exp(b-theta))

def variant(form, a, i):
    """Параметр импортированной формы и номер позиции создают условие и эталон."""
    c = a+i
    x = -6+4*i
    if form == "сумма":
        return f"x + {c} = {x+c}", str(x)
    if form == "коэффициент":
        return f"2x + {c} = {2*x+c}", str(x)
    if form == "перенос":
        return f"3x + {c} = x + {2*x+c}", str(x)
    if form == "подобные":
        return f"{c}x + x", f"{c+1}*x"
    if form == "скобки":
        return f"2(x + {c})", f"2*x+{2*c}"
    if form == "квадрат":
        return f"(x + {c})²", f"x^2+{2*c}*x+{c*c}"
    raise ValueError("Форма не входит в банк.")

def parse(raw, numeric=False):
    """Только числа, x и арифметика многочленов. Ввод не исполняется."""
    if len(raw) > 80:
        raise ValueError
    s = raw.strip().replace("−","-").replace(",",".").replace("²","^2")
    lex = re.findall(r"[0-9]+(?:\.[0-9]+)?|[()+*/^x-]|\s+|.",s)
    tokens = [z for z in lex if not z.isspace()]
    if not 1 <= len(tokens) <= 48 or (numeric and "x" in tokens):
        raise ValueError
    pos = 0
    def peek():
        return tokens[pos] if pos<len(tokens) else ""
    def get():
        nonlocal pos
        z = peek()
        pos += 1
        return z
    def guard(poly):
        if poly.degree()>4 or any(max(abs(int(a.p)).bit_length(), int(a.q).bit_length())>96 for a in poly.all_coeffs()):
            raise ValueError
        return poly
    def factor(depth):
        negative = peek()=="-"
        if peek() in ("+","-"):
            get()
        z=get()
        if z=="(" and depth<6:
            v=expression(depth+1)
            if get()!=")":
                raise ValueError
        elif z=="x":
            v=Poly(X,X,domain="QQ")
        elif re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6})?",z):
            v=Poly(Rational(z),X,domain="QQ")
        else:
            raise ValueError
        if peek()=="^":
            get()
            power=get()
            if power not in ("1","2","3","4"):
                raise ValueError
            v=guard(v**int(power))
        return -v if negative else v
    def term(depth):
        v=factor(depth)
        while peek() in ("*","/"):
            op=get()
            start=pos
            w=factor(depth)
            if op=="*":
                v=guard(v*w)
            else:
                if "x" in tokens[start:pos] or w.is_zero or w.degree()!=0:
                    raise ValueError
                v=guard(v.mul_ground(1/w.nth(0)))
        return v
    def expression(depth):
        v=term(depth)
        while peek() in ("+","-"):
            op=get()
            w=term(depth)
            v=guard(v+w if op=="+" else v-w)
        return v
    result=expression(0)
    if pos!=len(tokens):
        raise ValueError
    return result

def grade(raw, key, topic):
    try:
        submitted=parse(raw,topic=="Уравнения")
    except ValueError:
        return None
    return int(submitted==parse(key))

