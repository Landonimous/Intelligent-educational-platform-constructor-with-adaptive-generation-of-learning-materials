"""Воспроизводимая проверка подбора. Python 3.10+, только стандартная библиотека."""
from math import exp, isclose
from pathlib import Path
from statistics import mean, stdev
from random import Random
import csv
import argparse
from io import StringIO

БАНК = tuple(i / 2 for i in range(-5, 6))
УРОВНИ = (-1.5, -0.75, 0.0, 0.75, 1.5)
МЕТОДЫ = ('Цикл', 'Цель 0,50', 'Цель 0,70')
ШАГИ = 33
ПОВТОРЫ = 200
ОСНОВНОЙ_ШАГ = 0.4
КАТАЛОГ = Path(__file__).resolve().parent

def вероятность(уровень, трудность):
    return 1 / (1 + exp(трудность - уровень))

def выбор(уровень, банк, цель=0.70):
    if not банк:
        raise ValueError('Нет подходящих заданий')
    return min(банк, key=lambda b: (round(abs(вероятность(уровень,b) - цель),12), b))

def информация(уровень, трудность):
    p = вероятность(уровень, трудность)
    return p * (1 - p)

def обновить(уровень, трудность, ответ, шаг=ОСНОВНОЙ_ШАГ):
    if ответ is None:
        return уровень
    if ответ not in (0, 1):
        raise ValueError('Ожидался двоичный ответ')
    return уровень + шаг * (ответ - вероятность(уровень, трудность))

def вариант(номер):
    # 6 коэффициентов и 11 свободных членов, задача ax + c = d
    if not 0 <= номер < 66:
        raise ValueError('Банк вариантов исчерпан')
    a, c, корень = 2 + номер // 11, номер % 11 - 5, (7*номер + 2) % 13 - 6
    return a, c, a*корень + c, корень

def реестр(все=True):
    """В основной учебной группе 60 условий. Оставшиеся 6 выделены отдельно."""
    for i in range(66):
        a, c, d, x = вариант(i)
        if not все and c == 0:
            continue
        группа = 'Отдельная группа' if c == 0 else 'Основная группа'
        левая = f'{a}x' if not c else f'{a}x {"+" if c > 0 else "−"} {abs(c)}'
        yield (i, a, c, d, x, f'{левая} = {d}', int(c == 0), группа)

def таблица_вариантов(все=True):
    буфер = StringIO(newline='')
    запись = csv.writer(буфер, delimiter=';')
    запись.writerow(['Номер с нуля', 'a', 'c', 'd', 'Корень', 'Условие',
                     'Нулевой свободный член (1 — да)', 'Группа'])
    запись.writerows(реестр(все))
    return буфер.getvalue().encode('utf-8-sig')

def показать():
    print('\nГенератор уравнений. Отдельный пример из 66 вариантов.')
    a, c, d, x = вариант(9)
    print(f'Вариант № 9. {a}x + {c} = {d}. Корень {x}.')
    print('Трудность уравнений по ответам учеников не измерялась.')

    print('\nРасчёт выбора без привязки к уравнениям. Цель 0,70. Шаг 0,4.')
    банк = (-1.5, -1.0, -0.5)
    print('Доступные трудности −1,5, −1 и −0,5. Начальная оценка 0.')
    for ответы in ('11', '00'):
        оценка = 0.0
        print(f'\nВетвь {ответы}. Единица означает верный ответ, ноль означает ошибку.')
        for номер, знак in enumerate(ответы, 1):
            b = выбор(оценка, банк)
            p = вероятность(оценка, b)
            оценка = обновить(оценка, b, int(знак))
            print(f'Выдача {номер}   b = {b:g}   P = {p:.4f}   '
                  f'ответ {знак}   оценка после ответа {оценка:.5f}'.replace('.', ','))
        b = выбор(оценка, банк)
        print(f'Выдача 3   b = {b:g}   P = {вероятность(оценка, b):.4f}'.replace('.', ','))

def проверки():
    if not __debug__:
        raise RuntimeError('Для запуска самопроверок отключите оптимизацию Python.')
    assert isclose(вероятность(0,0),0.5)
    assert ОСНОВНОЙ_ШАГ == 0.4
    for уровень in УРОВНИ:
        b = выбор(уровень, БАНК, 0.5)
        assert isclose(информация(уровень,b),
                       max(информация(уровень,t) for t in БАНК),abs_tol=1e-12)
    assert выбор(0,БАНК,0.5)==0 and выбор(0,БАНК,0.7)==-1
    assert выбор(0,(-1,1)) == -1
    assert выбор(0,(1,-1),0.5)==-1
    assert isclose(обновить(0,-1,1),0.10757656855,abs_tol=1e-9)
    assert isclose(обновить(0,-1,0),-0.29242343145,abs_tol=1e-9)
    assert обновить(0.1,-1,None)==0.1
    assert len({вариант(i)[:3] for i in range(66)}) == 66
    for i in range(66):
        a,c,d,x=вариант(i)
        assert a != 0 and a*x + c == d
    assert [r[0] for r in реестр() if r[6]] == [5,16,27,38,49,60]
    assert len(list(реестр(False))) == 60
    assert all(r[2] != 0 for r in реестр(False))
    try:
        выбор(0,())
    except ValueError:
        pass
    else:
        raise AssertionError('Пустой банк')
    print('Формулы и подбор проверены. Из 66 уравнений 60 имеют c ≠ 0, ещё 6 имеют c = 0.')

def серия(истина, шум, режим, смещение):
    оценка, отклонения, ответы, ошибки = 0.0, [], [], []
    for i,u in enumerate(шум):
        b = БАНК[i % len(БАНК)] if режим==0 else выбор(оценка,БАНК,(0.5,0.7)[режим-1])
        p = вероятность(истина, b + смещение)
        r = int(u < p)
        оценка = обновить(оценка, b, r)
        отклонения.append(abs(p-0.7))
        ответы.append(r)
        ошибки.append(abs(истина-оценка))
    return (mean(отклонения), mean(ответы), ошибки[10], ошибки[21], ошибки[-1])

def расчёт():
    путь = Path(__file__).resolve().parent
    шапка = ['Смещение','Способ','Отклонение от 0,70','Доля верных','Ошибка 11','Ошибка 22','Ошибка 33']
    def ряд(список):
        return [str(round(x,8)).replace('.',',') if isinstance(x,float) else x for x in список]
    with (путь/'Серии.csv').open('w',encoding='utf-8-sig',newline='') as f, (путь/'Сводка.csv').open('w',encoding='utf-8-sig',newline='') as g:
        w=csv.writer(f,delimiter=';')
        v=csv.writer(g,delimiter=';')
        w.writerow(['Начальное число','Заданный уровень']+шапка)
        v.writerow(шапка+['Стандартное отклонение ошибки 33'])
        for сдвиг in (0.0,0.5):
            for m,метод in enumerate(МЕТОДЫ):
                строки=[]
                for j,t in enumerate(УРОВНИ):
                    for k in range(ПОВТОРЫ):
                        seed=20261215+j*ПОВТОРЫ+k
                        rng=Random(seed)
                        результат=серия(t,[rng.random() for _ in range(ШАГИ)],m,сдвиг)
                        строки.append(результат)
                        w.writerow(ряд([seed,t,сдвиг,метод,*результат]))
                итог=ряд([сдвиг,метод,*map(mean,zip(*строки)),stdev(x[-1] for x in строки)])
                v.writerow(итог)
                print(*итог)

if __name__ == '__main__':
    парсер = argparse.ArgumentParser(description=__doc__)
    парсер.add_argument('--расчёт', action='store_true', help='обновить 2 таблицы имитации и реестр уравнений')
    парсер.add_argument('--варианты', action='store_true', help='записать только реестр уравнений')
    параметры = парсер.parse_args()
    проверки()
    показать()
    if параметры.варианты or параметры.расчёт:
        (КАТАЛОГ / 'Варианты.csv').write_bytes(таблица_вариантов())
        print('Сохранён файл «Варианты.csv».')
    if параметры.расчёт:
        расчёт()

