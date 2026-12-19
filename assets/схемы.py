"""Пять проектных схем ВКР. Python 3.10+, Pillow, шрифты Arial и Arial Bold.

Запуск из любого каталога. Печать в ширину 16,5 см при высоте до 16 см.
Программа строит схемы заново и проверяет поля, размеры и пересечения надписей.
"""
from functools import lru_cache
from math import atan2, cos, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
W = 1200
S = 3
WIDTH_CM = 16.5
MAX_HEIGHT_CM = 16.0
DPI = W * S * 2.54 / WIDTH_CM
INK, BLUE, FOREST, OCHRE = '#142F4B', '#114C87', '#006350', '#874405'
LIGHT, MINT, SAND = '#EAF3FF', '#E4F6F0', '#FFF1D8'
GRID, LINE, MUTED = '#B2C7D8', '#38536E', '#3D5872'
WHITE, PALE = '#FFFFFF', '#F3F8FC'
NAVY = (BLUE, LIGHT)
GREEN = (FOREST, MINT)
GOLD = (OCHRE, SAND)


def px(values):
    return tuple(round(v * S) for v in values)


@lru_cache(maxsize=32)
def face(size, bold):
    return ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf', size * S)


class Figure:
    def __init__(self, stem, h):
        self.stem, self.h = stem, h
        if h * WIDTH_CM / W > MAX_HEIGHT_CM:
            raise ValueError(f'{stem}.png превышает допустимую высоту')
        self.img = Image.new('RGB', px((W, h)), WHITE)
        self.draw = ImageDraw.Draw(self.img)
        self.labels = []

    def save(self):
        for i, (a, t) in enumerate(self.labels):
            for b, u in self.labels[i + 1:]:
                if (min(a[2], b[2]) + 3 > max(a[0], b[0])
                        and min(a[3], b[3]) + 3 > max(a[1], b[1])):
                    raise ValueError(f'В {self.stem}.png пересекаются надписи «{t}» и «{u}»')
        self.img.save(HERE / (self.stem + '.png'), dpi=(DPI, DPI))
        height = f'{self.h * WIDTH_CM / W:.2f}'.replace('.', ',')
        print(f'{self.stem}.png   16,5 см × {height} см')

    def rect(self, left, top, right, bottom, fill, stroke=None, width=2, radius=0):
        self.draw.rounded_rectangle(px((left, top, right, bottom)), radius * S,
                                    fill=fill, outline=stroke, width=width * S)

    def label(self, x, y, value, size=26, color=INK, bold=False, bg=None,
              limit=None, line_gap=5):
        if size * S * 72 / DPI < 10:
            raise ValueError(f'В {self.stem}.png кегль меньше 10 пт для надписи «{value}»')
        font = face(size, bold)
        bounds = self.draw.multiline_textbbox((0, 0), value, font=font,
                                              align='center', spacing=line_gap * S)
        w, h = ((bounds[i + 2] - bounds[i]) / S for i in (0, 1))
        box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        if box[0] < 2 or box[1] < 2 or box[2] > W - 2 or box[3] > self.h - 2:
            raise ValueError(f'В {self.stem}.png надпись «{value}» выходит за край')
        if limit and (w > limit[0] or h > limit[1]):
            raise ValueError(f'В {self.stem}.png тесное поле для «{value}». '
                             f'Требуется {round(w)} × {round(h)}, есть {limit}')
        if bg:
            self.rect(box[0] - 4, box[1] - 3, box[2] + 4, box[3] + 3, bg)
        self.labels.append((box, value))
        self.draw.multiline_text((x * S - (bounds[2] + bounds[0]) / 2,
                                  y * S - (bounds[3] + bounds[1]) / 2), value, font=font,
                                 align='center', spacing=line_gap * S, fill=color)

    def line(self, *points, color=LINE, width=3, dashed=False):
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            if not dashed:
                self.draw.line([px((x1, y1)), px((x2, y2))], fill=color, width=width * S)
                continue
            distance = max(abs(x2 - x1), abs(y2 - y1))
            for p in range(0, round(distance), 17):
                seg = []
                for near in (p, min(p + 10, distance)):
                    f = near / distance
                    seg.append(px((x1 + f * (x2 - x1), y1 + f * (y2 - y1))))
                self.draw.line(seg, fill=color, width=width * S)

    def arrow(self, *points, color=LINE, dashed=False, tip=16):
        self.line(*points, color=color, dashed=dashed)
        (a, b), (x, y) = points[-2:]
        direction = atan2(y - b, x - a)
        corners = [(x - tip * cos(direction + t), y - tip * sin(direction + t))
                   for t in (-0.45, 0.45)]
        if dashed:
            self.line(corners[0], (x, y), corners[1], color=color)
        else:
            self.draw.polygon([px((x, y)), *map(px, corners)], fill=color)

    def box(self, x, y, w, h, value, palette=NAVY, size=27, radius=14):
        border, fill = palette
        self.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, fill, border, 3, radius)
        self.label(x, y, value, size, border, True, limit=(w - 16, h - 13))

    def marker(self, x, y, end=False):
        rings = [(17, INK), (13, WHITE), (9, INK)] if end else [(12, INK)]
        for r, fill in rings:
            self.draw.ellipse(px((x - r, y - r, x + r, y + r)), fill=fill)

    def diamond(self, x, y, decision=True, w=29, h=21):
        corners = [(x - w, y), (x, y - h), (x + w, y), (x, y + h), (x - w, y)]
        self.draw.polygon([px(i) for i in corners], fill=SAND if decision else WHITE)
        self.line(*corners, color=OCHRE if decision else LINE)

    def lanes(self, edges, titles):
        for i, (left, right, title) in enumerate(zip(edges, edges[1:], titles)):
            self.rect(left, 1, right, self.h - 1, PALE if i % 2 else WHITE, GRID)
            self.rect(left, 1, right, 62, INK)
            self.label((left + right) / 2, 31, title, 30, WHITE, True)
            if i:
                self.line((left, 1), (left, 62), color=GRID, width=2)


def manual():
    f = Figure('as-is', 1002)
    f.lanes([1, 600, 1199], ['Репетитор', 'Ученик'])
    f.marker(318, 95)
    f.arrow((318, 107), (318, 133))
    f.box(318, 178, 497, 90, 'Выбрать тему по записям\nо прошлых занятиях', size=29)
    f.arrow((318, 223), (318, 246))
    f.diamond(318, 267, False)
    f.arrow((318, 288), (318, 316))
    f.box(318, 368, 497, 104, 'Вручную составить задание\nи подготовить эталон или тесты', size=29)
    f.arrow((567, 368), (650, 368))
    f.box(900, 368, 500, 104, 'Получить условие\nи решить задачу', GREEN, 29)
    f.arrow((900, 420), (900, 475))
    f.box(900, 527, 500, 104, 'Отправить ответ\nрепетитору', GREEN, 29)
    f.arrow((650, 527), (567, 527))
    f.box(318, 527, 497, 104, 'Найти исходное условие\nи проверить решение', size=29)
    f.arrow((318, 579), (318, 633))
    f.box(318, 685, 497, 104, 'Записать ошибки и выбрать\nтрудность следующей задачи', size=29)
    f.arrow((567, 685), (650, 685))
    f.box(900, 685, 500, 104, 'Получить результат\nи разбор ошибок', GREEN, 29)
    f.arrow((900, 737), (900, 813))
    f.diamond(900, 834)
    f.arrow((871, 834), (29, 834), (29, 267), (289, 267))
    f.label(373, 804, '[нужно ещё одно задание]', 27, OCHRE, True)
    f.arrow((900, 855), (900, 939))
    f.label(1049, 897, '[занятие окончено]', 26, OCHRE, True)
    f.marker(900, 956, True)
    f.save()


def target_process():
    f = Figure('to-be', 1158)
    f.lanes([1, 330, 880, 1199], ['Репетитор', 'Платформа', 'Ученик'])
    f.marker(165, 86)
    f.arrow((165, 98), (165, 115), tip=12)
    f.box(165, 165, 306, 100, 'Загрузить банк,\nутвердить версию,\nназначить серию', size=26)
    f.arrow((318, 156), (391, 156))
    f.box(605, 156, 428, 78, 'Проверить права\nи открыть серию')
    f.arrow((605, 195), (605, 210), tip=11)
    f.diamond(605, 227, False, 26, 17)
    f.arrow((605, 244), (605, 259), tip=11)
    f.diamond(605, 276, True, 26, 17)
    f.arrow((579, 276), (318, 276))
    f.label(451, 253, '[нет заданий]', 26, OCHRE, True)
    f.box(165, 298, 306, 84, 'Пополнить банк\nзаданий', size=26)
    f.arrow((165, 256), (165, 227), (579, 227))
    f.arrow((605, 293), (605, 312), tip=13)
    f.label(744, 284, '[есть задания]', 26, OCHRE, True)
    f.box(605, 351, 428, 78, 'Выбрать трудность,\nсохранить вариант')
    f.arrow((819, 351), (895, 351))
    f.box(1026, 351, 262, 82, 'Решить задачу,\nотправить ответ', GREEN, 26)
    f.arrow((1026, 392), (1026, 431), (875, 431))
    f.diamond(855, 431, False, 20, 18)
    f.arrow((835, 431), (615, 431))
    f.diamond(586, 431)
    f.arrow((557, 431), (453, 431), (453, 484))
    f.arrow((586, 452), (586, 461), (674, 461), (674, 484), tip=14)
    f.label(451, 411, '[математика]', 26, OCHRE, True)
    f.label(751, 458, '[Python]', 26, OCHRE, True)
    f.box(453, 524, 214, 80, 'Проверить\nв SymPy', size=26)
    f.box(674, 524, 210, 80, 'Проверить\nв pytest', size=26)
    f.arrow((453, 564), (453, 597), (560, 597))
    f.arrow((674, 564), (674, 597), (612, 597))
    f.diamond(586, 597, False, 26, 18)
    f.arrow((586, 615), (586, 636), tip=14)
    f.diamond(586, 657)
    f.arrow((557, 657), (318, 657))
    f.label(436, 635, '[спор]', 26, OCHRE, True)
    f.box(165, 657, 306, 94, 'Принять решение\nи указать причину', GOLD, 26)
    f.arrow((615, 657), (724, 657))
    f.label(661, 635, '[сбой]', 26, OCHRE, True)
    f.diamond(750, 657, True, 26, 18)
    f.arrow((776, 657), (855, 657), (855, 449), color=OCHRE)
    f.label(778, 602, '[повторов\nменьше 2]', 26, OCHRE, True)
    f.arrow((750, 675), (750, 722))
    f.label(663, 703, '[2 повтора]', 26, OCHRE, True)
    f.box(690, 763, 246, 82, 'Отложить до\nразбора сбоя', GOLD, 26)
    f.arrow((813, 763), (835, 763), tip=14)
    f.marker(852, 763, True)
    f.arrow((586, 678), (586, 687), (432, 687), (432, 755))
    f.label(497, 723, '[итог]', 26, OCHRE, True)
    f.arrow((165, 704), (165, 773), (406, 773))
    f.diamond(432, 773, False, 26, 18)
    f.arrow((432, 791), (432, 817))
    f.box(605, 877, 516, 120, 'Записать итог и событие.\nУчесть 1-й итог, если подсказку\nне открыли до 1-й отправки', GREEN, 26)
    f.arrow((863, 877), (895, 877))
    f.box(1026, 877, 262, 96, 'Увидеть итог\nи пояснение', GREEN, 26)
    f.arrow((1026, 925), (1026, 963))
    f.diamond(1026, 984)
    f.arrow((1055, 984), (1178, 984), (1178, 227), (631, 227), color=FOREST)
    f.label(1106, 959, '[ещё]', 26, FOREST, True)
    f.arrow((1026, 1005), (1026, 1050), (819, 1050))
    f.label(1026, 1082, '[конец серии]', 26, OCHRE, True)
    f.box(605, 1050, 428, 90, 'Составить отчёт\nпо журналу событий')
    f.arrow((391, 1050), (318, 1050))
    f.box(165, 1050, 306, 90, 'Изучить отчёт\nпо серии', GREEN, 26)
    f.arrow((165, 1095), (165, 1117), tip=13)
    f.marker(165, 1134, True)
    f.save()


def data_model():
    f = Figure('data', 1155)

    def entity(x, top, h, title, body, w=480):
        f.rect(x - w / 2, top, x + w / 2, top + h, PALE, BLUE, 3)
        f.rect(x - w / 2, top, x + w / 2, top + 50, INK)
        f.label(x, top + 25, title, 28, WHITE, True)
        f.label(x, top + (h + 50) / 2, body, 26, limit=(w - 16, h - 60))

    def vertical(x, top, bottom, upper='1', lower='0..*'):
        f.line((x, top), (x, bottom))
        f.label(x + 33, top + 18, upper, 26, BLUE, True)
        f.label(x + 33, bottom - 18, lower, 26, BLUE, True)

    entity(335, 5, 159, 'Профиль',
           'PK  ученик, тема\nУровень, число ответов,\nверсия записи')
    entity(938, 5, 159, 'Шаблон',
           'PK  код шаблона\nАвтор, тема, тип задания,\nсостояние')
    entity(335, 232, 186, 'Серия заданий',
           'PK  код серии\nFK  ученик, тема\nРепетитор, срок, число заданий,\nсостояние серии')
    entity(938, 232, 186, 'Версия шаблона',
           'PK  код версии\nFK  код шаблона\nТрудность, правила, область,\nэталон или ссылка на тесты')
    entity(335, 492, 244, 'Вариант',
           'PK  код варианта\nFK  код серии\nКод версии, условие, параметры,\nэталон или код версии тестов,\nуровень, вероятность, время\nпоказа и открытия подсказки')
    entity(938, 492, 244, 'Попытка',
           'PK  код попытки\nFK  код варианта\nКлюч запроса, ввод и время\nотправки, версия проверки,\nхеш тестов, статус, итог,\nпризнак учёта')
    entity(335, 817, 192, 'Изменение уровня',
           'PK, FK  код варианта\nFK  код попытки\nFK  ученик, тема\nУровень до и после')
    entity(938, 817, 192, 'Событие',
           'PK  код события\nFK  код попытки, если есть\nТип события, тип и код объекта,\nавтор, время, причина')
    vertical(335, 164, 232)
    vertical(938, 164, 232)
    vertical(228, 418, 492)
    f.line((836, 418), (836, 455), (466, 455), (466, 492))
    f.label(867, 436, '1', 26, BLUE, True)
    f.label(502, 474, '0..*', 26, BLUE, True)
    f.line((575, 619), (698, 619))
    f.label(596, 596, '1', 26, BLUE, True)
    f.label(666, 596, '0..*', 26, BLUE, True)
    vertical(228, 736, 817, '1', '0..1')
    f.line((802, 736), (802, 774), (466, 774), (466, 817))
    f.label(834, 754, '1', 26, BLUE, True)
    f.label(504, 798, '0..1', 26, BLUE, True)
    vertical(1018, 736, 817, '0..1', '1..*')
    f.line((95, 85), (28, 85), (28, 913), (95, 913))
    f.label(66, 63, '1', 26, BLUE, True)
    f.label(65, 890, '0..*', 26, BLUE, True)
    f.rect(7, 1031, 1193, 1146, LIGHT, None, radius=12)
    f.label(600, 1089, 'PK обозначает первичный ключ, FK указывает на связанную запись.\n'
                       'Код версии связывает данные 2 сервисов на уровне приложения.\n'
                       'До 1-й попытки событие относится к версии, серии или варианту.',
            26, INK, limit=(1162, 107))
    f.save()


def architecture():
    f = Figure('containers', 1158)

    def app(x, y, w, h, title, body, pal=NAVY):
        color, fill = pal
        f.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, fill, color, 3, 12)
        f.label(x, y - h / 2 + 30, title, 27, color, True, limit=(w - 14, 35))
        f.label(x, y + 22, body, 26, INK, limit=(w - 15, h - 63))

    def store(x, y, w, title, body):
        f.rect(x - w / 2, y - 79, x + w / 2, y + 79, PALE, LINE, 3, 9)
        f.line((x - w / 2, y - 27), (x + w / 2, y - 27), color=LINE, width=2)
        f.label(x, y - 53, title, 26, INK, True, limit=(w - 10, 35))
        f.label(x, y + 25, body, 26, INK, limit=(w - 14, 91))

    f.box(600, 41, 864, 70, 'Репетитор и ученик в браузере', GREEN, 29)
    f.arrow((600, 76), (600, 130))
    f.label(686, 103, 'HTTPS', 26, BLUE, True)
    app(600, 193, 1184, 126, 'Веб-приложение с API',
        'Проверяет роль и передаёт контекст назначения.\nПоказывает ученику условие без эталона и тестов.')
    for x, label in ((192, 'Импорт банка'), (620, 'Серия, ответ, решение по спору'),
                     (1048, 'Запрос отчёта')):
        f.arrow((x, 256), (x, 334))
        f.label(x, 290, label, 26, LINE, True, WHITE)

    app(192, 430, 292, 192, 'Сервис контента',
        'Публикация версий,\nпоиск кандидатов,\nгенерация варианта\nвыбранной версии')
    app(620, 430, 306, 192, 'Ядро адаптации',
        'Выбор трудности,\nзапись варианта,\nитога и события,\nобновление профиля', GREEN)
    app(1048, 430, 292, 192, 'Сервис аналитики',
        'Карта ошибок,\nдинамика времени,\nпрогноз балла при\nналичии данных')
    for y, label, request in ((377, 'Поиск', True), (424, 'Список', False),
                              (471, 'Версия', True), (518, 'Вариант', False)):
        start, end = (467, 338) if request else (338, 467)
        f.arrow((start, y), (end, y))
        f.label(402, y - 21, label, 26, LINE, True)

    f.arrow((773, 430), (902, 430), color=FOREST)
    f.label(837, 407, 'События', 26, FOREST, True)
    for x in (192, 620, 1048):
        f.arrow((x, 526), (x, 586))
        f.label(x + 54, 554, 'SQL', 26, LINE, True)
    store(192, 665, 292, 'База контента', 'Банк шаблонов,\nправила, версии,\nзакрытые тесты')
    store(620, 665, 366, 'PostgreSQL ядра', 'Серии, варианты, попытки,\nпрофили и их изменения,\nжурнал событий, очередь')
    store(1048, 665, 292, 'База аналитики', 'Уникальные коды\nсобытий, проекции,\nплан экзамена')
    f.arrow((485, 526), (485, 557), (399, 557), (399, 834))
    f.arrow((841, 834), (841, 557), (755, 557), (755, 526))
    f.arrow((46, 430), (16, 430), (16, 806), (168, 806), (168, 834))
    f.label(150, 778, 'Тесты по версии', 26, LINE, True)
    f.label(470, 784, 'Задание и ключ попытки', 26, BLUE, True, WHITE)
    f.label(902, 784, 'Вердикт и ключ попытки', 26, FOREST, True, WHITE)
    f.rect(8, 834, 1192, 1150, WHITE, LINE, 3, 16)
    f.label(600, 868, 'Сервис проверки и изолированное исполнение', 28, INK, True)
    app(287, 993, 516, 176, 'Доверенный обработчик',
        'Ограниченная грамматика и SymPy.\nДля Python pytest сравнивает\nвывод с эталоном вне контейнера.')
    app(925, 993, 490, 176, 'Одноразовый контейнер Docker',
        '1 тест Python, без сети,\nбез эталонов и доступа к базе.\nЛимиты 3 с и 128 МиБ', GOLD)
    f.arrow((545, 969), (680, 969))
    f.label(613, 946, 'Вход', 26, LINE, True)
    f.arrow((680, 1040), (545, 1040))
    f.label(613, 1017, 'Вывод', 26, LINE, True)
    f.label(600, 1114, 'Ученическая программа получает только входные данные 1 теста.', 26, MUTED)
    f.save()


def sequence():
    f = Figure('sequence', 1158)
    ui, core, db, worker = 147, 452, 756, 1045
    for x, title in ((ui, 'Веб-приложение'), (core, 'Ядро адаптации'),
                     (db, 'База ядра'), (worker, 'Сервис проверки')):
        f.box(x, 43, 276, 74, title, GREEN if x == core else NAVY, 26, 8)
        f.line((x, 80), (x, 1060), color='#8BA4BA', width=2, dashed=True)

    def msg(a, b, y, text, dashed=False, color=BLUE):
        f.arrow((a, y), (b, y), color=color, dashed=dashed)
        f.label((a + b) / 2, y - 22, text, 26, INK, bg=WHITE)

    def fragment(left, top, right, bottom, kind, condition, color=LINE):
        f.rect(left, top, right, bottom, None, color, 2)
        f.line((left, top + 39), (left + 64, top + 39), (left + 80, top + 24),
               (left + 80, top), color=color, width=2)
        f.label(left + 33, top + 18, kind, 26, color, True)
        f.label((left + right) / 2 + 28, top + 20, condition, 26, color, True, WHITE)

    msg(ui, core, 127, 'Ответ и ключ запроса')
    msg(core, db, 180, 'Попытка и задание')
    msg(core, worker, 233, 'Задание и ключ попытки')
    msg(worker, core, 286, 'Вердикт, спор или сбой с ключом попытки')
    fragment(8, 305, 1192, 566, 'alt', '[сбой среды исполнения]', OCHRE)
    msg(core, db, 392, 'Повтор или разбор', color=OCHRE)
    f.label(975, 365, 'После 2 повторов\nнужен разбор сбоя', 26, OCHRE, True, WHITE)
    f.line((8, 411), (1192, 411), color=OCHRE, width=2, dashed=True)
    f.label(600, 435, '[спорный ответ]', 26, OCHRE, True, WHITE)
    msg(core, ui, 497, 'Запрос репетитору', color=OCHRE)
    msg(ui, core, 548, 'Решение и причина', color=OCHRE)
    f.label(848, 500, 'До окончательного решения\nуровень не меняется', 26, OCHRE, True, WHITE)

    fragment(8, 580, 1192, 1062, 'opt', '[получен окончательный итог]', FOREST)
    msg(core, db, 663, 'Итог, событие, уровень¹', color=FOREST)
    msg(db, core, 714, 'Запись подтверждена', True, FOREST)
    f.label(231, 669, 'Одна транзакция', 26, FOREST, True, WHITE)
    msg(core, worker, 765, 'Подтвердить приём результата', True, FOREST)
    fragment(345, 785, 1170, 987, 'opt', '[подтверждение потеряно]')
    msg(worker, core, 863, 'Повтор результата с тем же ключом')
    msg(core, db, 915, 'Найти итог по ключу')
    msg(core, worker, 967, 'Подтвердить без пересчёта', True, FOREST)
    msg(core, ui, 1041, 'Показать итог', True, FOREST)
    f.label(600, 1111, '¹ Уровень меняется только по 1-му итогу варианта. Если до 1-й отправки\n'
                       'ученик открыл подсказку, все попытки остаются в истории без изменения уровня.',
            26, INK, limit=(1180, 73))
    f.save()


if __name__ == '__main__':
    manual()
    target_process()
    data_model()
    architecture()
    sequence()
