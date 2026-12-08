"""Format the academic report using the supplied DOCX layout and actual project results."""
import argparse
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageOps

from build_documents import (
    DATA, DEPARTMENT, DOCS, RISKS, ROLES, SAVED, TEAM, TEACHER, TECH, TITLE,
    UNIVERSITY, WITH_TOOL, WORK, kz_number, screenshot_path,
)

FONT = "Times New Roman"
BLACK = RGBColor(0, 0, 0)
CONTENTS = [
    ("intro", "КІРІСПЕ", 3, 1),
    ("chapter1", "1. ҚАЛАЛЫҚ ӨТІНІШТЕРДІ ТАЛДАУДЫҢ ТЕОРИЯЛЫҚ НЕГІЗДЕРІ", 4, 1),
    ("11", "1.1. Қала тұрғындарының өтініштерін өңдеу мәселелері", 4, 2),
    ("12", "1.2. Smart City тұжырымдамасы және жасанды интеллект", 4, 2),
    ("13", "1.3. Өтініштерді қабылдау тәсілдерін салыстыру", 4, 2),
    ("chapter2", "2. SMART CITY ЖҮЙЕСІН ЖОБАЛАУ ЖӘНЕ ӘЗІРЛЕУ", 5, 1),
    ("21", "2.1. Мақсаты, міндеттері және пайдаланушылары", 5, 2),
    ("22", "2.2. Жүйенің құрылымы мен интерфейсі", 5, 2),
    ("23", "2.3. Қолданылған технологиялар", 6, 2),
    ("24", "2.4. Мәтінді талдау және жіктеу алгоритмі", 6, 2),
    ("25", "2.5. Фотосуретті талдау", 7, 2),
    ("26", "2.6. Басымдық және аудандар сызбасы", 7, 2),
    ("27", "2.7. Деректер жиынтығы және деректерді қорғау", 7, 2),
    ("chapter3", "3. ЖҮЙЕНІ ІСКЕ АСЫРУ ЖӘНЕ ТИІМДІЛІГІН БАҒАЛАУ", 8, 1),
    ("31", "3.1. Прототиптің жұмыс тәртібі", 8, 2),
    ("32", "3.2. Модельді бағалау және қолданбаны сынау", 8, 2),
    ("33", "3.3. Жұмыс кезеңдері мен команда міндеттері", 9, 2),
    ("34", "3.4. Қиындықтар және оларды шешу тәсілдері", 10, 2),
    ("35", "3.5. Артықшылықтары мен шектеулері", 10, 2),
    ("36", "3.6. Пайдасы және дамыту мүмкіндіктері", 11, 2),
    ("conclusion", "ҚОРЫТЫНДЫ", 12, 1),
    ("references", "ПАЙДАЛАНЫЛҒАН ӘДЕБИЕТТЕР ТІЗІМІ", 13, 1),
    ("appendix", "А ҚОСЫМШАСЫ. ПРОТОТИП ЭКРАНДАРЫ", 14, 1),
]
BY_ID = {key: (index, title, page, level) for index, (key, title, page, level) in enumerate(CONTENTS, 1)}
SOURCES = [
    ("International Telecommunication Union. ITU-T Y-series Supplement 37. Definition for smart sustainable city. 2016.",
     "https://www.itu.int/rec/T-REC-Y.Sup37-201604-I/en"),
    ("Scikit-learn. TfidfVectorizer. Ресми анықтамалық.",
     "https://scikit-learn.org/1.7/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html"),
    ("Scikit-learn. LogisticRegression. Ресми анықтамалық.",
     "https://scikit-learn.org/1.7/modules/generated/sklearn.linear_model.LogisticRegression.html"),
    ("FastAPI. Tutorial. Веб-қызметті әзірлеу құжаттамасы.",
     "https://fastapi.tiangolo.com/tutorial/"),
    ("SQLite. About SQLite. Дерекқор қозғалтқышының құжаттамасы.",
     "https://www.sqlite.org/about.html"),
    ("Google AI for Developers. Image understanding. Gemini API құжаттамасы.",
     "https://ai.google.dev/gemini-api/docs/image-understanding"),
    ("OpenAI. Images and vision. API құжаттамасы.",
     "https://platform.openai.com/docs/guides/images-vision"),
    ("SmartCity жобасының бастапқы файлдары. data/appeals.csv, docs/metrics.md, docs/checklist.md.",
     None),
]


def xml(tag, **attributes):
    node = OxmlElement("w:" + tag)
    for key, value in attributes.items():
        node.set(qn("w:" + key), str(value))
    return node


def field(paragraph, instruction, value):
    paragraph.add_run()._r.append(xml("fldChar", fldCharType="begin"))
    code = xml("instrText")
    code.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    code.text = f" {instruction} "
    paragraph.add_run()._r.append(code)
    paragraph.add_run()._r.append(xml("fldChar", fldCharType="separate"))
    paragraph.add_run(str(value))
    paragraph.add_run()._r.append(xml("fldChar", fldCharType="end"))


def clean_styles(doc):
    definitions = [
        ("Normal", 14, WD_ALIGN_PARAGRAPH.JUSTIFY, 1.5, 1.25, 0, 0, False),
        ("Heading 1", 14, WD_ALIGN_PARAGRAPH.CENTER, 1.0, 0, 0, 13, True),
        ("Heading 2", 14, WD_ALIGN_PARAGRAPH.LEFT, 1.0, 0, 9, 5, True),
        ("Report Cover", 14, WD_ALIGN_PARAGRAPH.CENTER, 1.15, 0, 0, 0, False),
        ("Report Break", 1, WD_ALIGN_PARAGRAPH.LEFT, 1.0, 0, 0, 0, False),
        ("Report Contents", 14, WD_ALIGN_PARAGRAPH.LEFT, 1.0, 0, 0, 3, False),
        ("Report Table", 11.5, WD_ALIGN_PARAGRAPH.LEFT, 1.0, 0, 0, 0, False),
        ("Report Caption", 12, WD_ALIGN_PARAGRAPH.CENTER, 1.0, 0, 4, 7, False),
        ("Report Reference", 13, WD_ALIGN_PARAGRAPH.LEFT, 1.15, 0, 0, 9, False),
        ("Footer", 12, WD_ALIGN_PARAGRAPH.CENTER, 1.0, 0, 0, 0, False),
    ]
    for name, size, alignment, line, indent, before, after, bold in definitions:
        style = doc.styles[name] if name in doc.styles else doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.font.name = FONT
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.italic = False
        style.font.color.rgb = BLACK
        rfonts = style.element.get_or_add_rPr().rFonts
        for attribute in ("ascii", "hAnsi", "cs", "eastAsia"):
            rfonts.set(qn("w:" + attribute), FONT)
        for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            rfonts.attrib.pop(qn("w:" + attr), None)
        fmt = style.paragraph_format
        fmt.alignment = alignment
        fmt.line_spacing = line
        fmt.first_line_indent = Cm(indent)
        fmt.left_indent = fmt.right_indent = Cm(0)
        fmt.space_before, fmt.space_after = Pt(before), Pt(after)
        fmt.keep_with_next = name.startswith("Heading")
        fmt.keep_together = name.startswith("Heading")
        fmt.widow_control = True
        fmt.page_break_before = False


def black_ink(root):
    for node in root.iter(qn("w:color")):
        node.attrib.clear()
        node.set(qn("w:val"), "000000")
    for node in root.iter(qn("w:shd")):
        node.attrib.clear()
        node.set(qn("w:val"), "clear")
        node.set(qn("w:fill"), "FFFFFF")
        node.set(qn("w:color"), "000000")
    for node in root.iter():
        if qn("w:color") in node.attrib:
            node.set(qn("w:color"), "000000")
        for key in ("themeColor", "themeTint", "themeShade", "themeFill", "themeFillTint", "themeFillShade"):
            node.attrib.pop(qn("w:" + key), None)


def mono_image(source, cutoff=173, crop=None):
    with Image.open(source) as image:
        if crop:
            image = image.crop(crop(image))
        mono = ImageOps.grayscale(image).point(lambda value: 0 if value < cutoff else 255, mode="1")
        stream = BytesIO()
        mono.save(stream, format="PNG", optimize=True)
        stream.seek(0)
        return stream


def picture(doc, image, width, alternative):
    p = doc.add_paragraph(style="Report Caption")
    p.paragraph_format.keep_with_next = True
    shape = p.add_run().add_picture(image, width=Cm(width))
    shape._inline.docPr.set("descr", alternative)
    return p


def plain(doc, value):
    return doc.add_paragraph(value)


def page_break(doc):
    doc.add_paragraph(style="Report Break").add_run().add_break(WD_BREAK.PAGE)


def heading(doc, key, new_page=False):
    index, title, _, level = BY_ID[key]
    if new_page:
        page_break(doc)
    p = doc.add_heading(title, level)
    start = xml("bookmarkStart", id=index, name="section_" + key)
    p._p.insert(1, start)
    p._p.append(xml("bookmarkEnd", id=index))
    return p


def table(doc, number, title, headers, rows, widths):
    caption = doc.add_paragraph(f"{number}-кесте – {title}", style="Report Caption")
    caption.alignment = WD_ALIGN_PARAGRAPH.LEFT
    caption.paragraph_format.keep_with_next = True
    grid = doc.add_table(rows=0, cols=len(headers))
    borders = xml("tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(xml(side, val="single", sz=4, color="000000"))
    grid._tbl.tblPr.insert_element_before(
        borders, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook",
    )
    grid.alignment = WD_TABLE_ALIGNMENT.CENTER
    grid.autofit = False
    for col, width in zip(grid.columns, widths):
        col.width = Cm(width)
    for i, values in enumerate([headers, *rows]):
        row = grid.add_row()
        properties = row._tr.get_or_add_trPr()
        properties.append(xml("cantSplit"))
        if i == 0:
            properties.append(xml("tblHeader"))
        for cell, value, width in zip(row.cells, values, widths):
            cell.width = Cm(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.style = "Report Table"
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.space_before = Pt(3)
            run = p.add_run(str(value))
            run.bold = i == 0
            run.font.color.rgb = BLACK
    return grid


def contents(doc):
    page_break(doc)
    title = doc.add_paragraph("МАЗМҰНЫ", style="Report Cover")
    title.runs[0].bold = True
    title.paragraph_format.space_after = Pt(15)
    for key, name, page, level in CONTENTS:
        p = doc.add_paragraph(style="Report Contents")
        fmt = p.paragraph_format
        if level == 2:
            fmt.left_indent = Cm(.45)
        fmt.tab_stops.add_tab_stop(Cm(16.35 if level == 1 else 15.9), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        anchor = xml("hyperlink", anchor="section_" + key)
        run = xml("r")
        if level == 1:
            prop = xml("rPr")
            prop.append(xml("b"))
            run.append(prop)
        t = xml("t")
        t.text = name
        run.append(t)
        anchor.append(run)
        p._p.append(anchor)
        p.add_run("\t")
        field(p, f"PAGEREF section_{key} \\h", page)


def title_page(doc, logo):
    entries = [
        "ҚАЗАҚСТАН РЕСПУБЛИКАСЫ ҒЫЛЫМ ЖӘНЕ ЖОҒАРЫ БІЛІМ МИНИСТРЛІГІ",
        UNIVERSITY,
        DEPARTMENT,
    ]
    for text in entries:
        p = doc.add_paragraph(text, style="Report Cover")
        p.paragraph_format.space_after = Pt(4)
        p.runs[0].bold = True
    if logo:
        p = picture(doc, mono_image(logo, cutoff=156), 4.2, "ALT университетінің эмблемасы")
        p.paragraph_format.space_before = Pt(25)
        p.paragraph_format.space_after = Pt(32)
    title = doc.add_paragraph("КЕЙС-ЖОБА БОЙЫНША ЕСЕП", style="Report Cover")
    title.runs[0].bold = True
    title.paragraph_format.space_after = Pt(10)
    doc.add_paragraph("«Жасанды интеллект» пәні", style="Report Cover").paragraph_format.space_after = Pt(10)
    p = doc.add_paragraph(f"«{TITLE}»", style="Report Cover")
    p.runs[0].bold = True
    p.paragraph_format.space_after = Pt(43)
    p = doc.add_paragraph(style="Report Cover")
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for i, line in enumerate([
        f"Тексерген – {TEACHER}",
        "Орындағандар",
        *TEAM,
        "Топ – [Топты енгізіңіз]",
        "Қорғау күні – [Қорғау күнін енгізіңіз]",
    ]):
        if i:
            p.add_run().add_break()
        p.add_run(line)
    city = doc.add_paragraph("Алматы, 2026", style="Report Cover")
    city.paragraph_format.space_before = Pt(190)


def report_body(doc):
    heading(doc, "intro", new_page=True)
    for text in [
        "Қала тұрғындары жол жабынының бұзылуы, қоқыстың жиналуы, жарықтың сөнуі, су мен жылу желілерінің іркілісі туралы әртүрлі арнамен хабарлай алады. Оператор өтініш мәтінін оқып, санатын және жауапты қызметті анықтайды. Бірнеше арна мен еркін жазылған мәтін бастапқы сұрыптауды қиындатады. Қате бағыттау қайталама өңдеуге және жауап мерзімінің ұзаруына әкелуі мүмкін.",
        "Жобаның өзектілігі Алматы тұрғындарының өтініштерін қабылдау, жіктеу және орындалу барысын бақылауды бір веб-интерфейске біріктірумен байланысты. Автоматты ұсыныс оператордың бастапқы жұмысына көмектеседі. Сенімі жеткіліксіз өтінішті адам тексереді.",
        "Зерттеу нысаны – қала мәселелері бойынша өтініштерді қабылдау мен өңдеу. Зерттеу пәні – қазақша және орысша мәтінді санатқа бөлу, басымдықты белгілеу және жауапты қызметті ұсыну әдістері.",
        "Мақсат – өтінішті тіркейтін, мәтінді бес санатқа бөлетін, басымдық пен қызметті ұсынатын және мәртебе тарихын сақтайтын оқу прототипін әзірлеу.",
        "Жұмыстың міндеттері – пайдаланушылардың әрекетін сипаттау, екі тілде жасанды дерек дайындау, модельді топтарға бөліп бағалау, браузер интерфейсін әзірлеу, жергілікті сақтау мен деректерді қорғау шараларын тексеру. Практикалық нәтиже ретінде веб-қосымша, деректер жиыны, бағалау есебі және қорғауға арналған материалдар дайындалды.",
    ]:
        plain(doc, text)

    heading(doc, "chapter1", new_page=True)
    heading(doc, "11")
    plain(doc, "Еркін мәтінде мәселе біркелкі сипатталмайды. Тұрғын нақты мекенжай орнына бағдар беруі, қазақша және орысша тіркестерді араластыруы немесе өтініште бірнеше мәселе көрсетуі мүмкін. Операторға санатпен қатар шұғылдық пен жауапты қызметті ажырату қажет.")
    heading(doc, "12")
    plain(doc, "ITU-T Y.Sup37 құжатында ақылды тұрақты қала ұғымы тұрғындардың өмір сапасын және қалалық қызметтердің тиімділігін арттыруға бағытталған ақпараттық-коммуникациялық технологиялармен байланыстырылады [1]. Бұл кейсте технология нақты бір жұмысқа, өтінішті алғашқы сұрыптауға қолданылады.")
    heading(doc, "13")
    plain(doc, "1-кестеде өтініш қабылдаудың үш тәсілі олардың жұмысына қарай салыстырылды. Кесте өлшенген тиімділік көрсеткіштерін қамтымайды.")
    table(doc, 1, "Өтініш қабылдау тәсілдерін салыстыру", ("Тәсіл", "Артықшылығы", "Шектеуі"), [
        ("Қоңырау және мессенджер", "Тұрғынға таныс байланыс арнасы", "Мәтін мен мәртебе бөлек тіркелуі мүмкін"),
        ("Санаты алдын ала таңдалатын нысан", "Кіріс дерегі біркелкі", "Тұрғын тиісті санатты білуі керек"),
        ("Smart City прототипі", "Еркін мәтіннен санат ұсынады және тарихты сақтайды", "Сенім төмен болса, оператор тексереді"),
    ], (4.1, 5.6, 6.7))

    heading(doc, "chapter2", new_page=True)
    heading(doc, "21")
    plain(doc, "Қала тұрғыны мәселені тіркеп, кодымен мәртебені біледі. Жауапты ұйымның операторы кезекті қарап, санат пен басымдықты түзетеді және мәртебені жаңартады. Қызмет басшысы аудан, санат пен мәртебе бойынша жүктемені шолып, сүзілген CSV есебін алады.")
    heading(doc, "22")
    plain(doc, "Браузер HTML, CSS және JavaScript интерфейсін ашады. FastAPI енгізілген деректерді тексеріп, жіктеу моделі мен басымдық ережелерін шақырады [4]. SQLite өтініштер мен мәртебе тарихын сақтайды [5]. Оқиғаны тіркеу мен мәртебені жаңарту бір транзакцияда орындалады.")
    table(doc, 2, "Өтініштің жүйеде өңделу реті", ("Кезең", "Кіріс және нәтиже"), [
        ("1. Қабылдау", "Аудан, мекенжай, сипаттама және қажет болса фото"),
        ("2. Талдау", "Санат, басымдық және қызмет ұсынысы немесе қолмен тексеру"),
        ("3. Тіркеу", "Өтініш нөмірі, бақылау коды және бастапқы мәртебе"),
        ("4. Өңдеу", "Оператордың шешімі, тарих және тұрғынға көрсетілетін мәртебе"),
    ], (4.0, 12.4))
    plain(doc, "Интерфейс үш экраннан тұрады. Өтініш нысанында мәтін енгізіледі. Нәтиже экранында тұрғын санатты, қызметті, бақылау кодын және мәртебе тарихын көреді. Оператор панелінде санат диаграммасы, аудан сызбасы және сүзілетін кесте бар. Экрандар А қосымшасында берілген.")

    heading(doc, "23", new_page=True)
    table(doc, 3, "Технологиялар және қолданылуы", ("Технология", "Қолданылуы"), TECH, (4.9, 11.5))
    heading(doc, "24")
    plain(doc, "Pandas UTF-8 форматындағы CSV жиынын оқиды. TF-IDF мәтінді ұзындығы 2–5 таңба болатын тізбектер арқылы сандық белгілерге айналдырады [2]. Логистикалық регрессия бес санаттың ықтималдығын есептейді [3]. Модель ең жоғары ықтималдық 0,62-ге жеткенде ғана санатты ұсынады.")
    plain(doc, "Санаттар – жол жабыны, қоқыс, жарық, сумен қамту және жылумен қамту. Үйретудің барлық қадамы тек оқыту бөлігіне бейімделеді. Бақылау үшін модель айналымы мен сынақ жиынының топтары бөлек ұсталады.")

    heading(doc, "25", new_page=True)
    plain(doc, "Фотосурет жүктеу міндетті емес. Сервер файл пішімін және көлемін тексеріп, суретті кішірейтеді және бастапқы метадеректі алып тастайды. Пайдаланушы келісім бергенде және API кілті болғанда Gemini немесе OpenAI фотодағы көрініске қазақша қысқа сипаттама қайтарады [6, 7]. Фото қорытындысы мәтін санатын өздігінен өзгертпейді. Сыртқы қызмет істемесе, өтініш мәтін бойынша тіркеледі.")
    heading(doc, "26")
    plain(doc, "Басымдық модель ықтималдығынан бөлек, қауіп, апат, қызметтің тоқтауы немесе жоспарлы жұмыс белгілерін тексеретін ережелермен беріледі. Санатқа сәйкес қызмет түрі мен келесі әрекет ұсынылады. Аудандар сызбасы өтініштер санын көрсетіп, аудан бойынша сүзеді. Прототипте мекенжай координатқа түрлендірілмейді.")
    heading(doc, "27")
    plain(doc, f"Оқу жиыны {DATA['total']} жасанды мәтіннен тұрады. CSV-де мәтін, тіл, санат, үлгі тобы және жасанды екені туралы белгі сақталған. Бір үлгінің қазақша және орысша нұсқалары бір топта қалады. Оқытуға {DATA['train']} мәтін, бағалауға {DATA['test']} мәтін алынды [8].")
    plain(doc, "Оператор панелі жергілікті компьютерде ашылады, оған кіру кодын баптауға болады. Тұрғынның бақылау кодымен ашылатын көріністе мекенжай мен бастапқы мәтін берілмейді. Сүзілген CSV есебіне бұл өрістер мен бақылау коды кірмейді. Фото SQLite файлына жазылмайды, API кілті сервердің жергілікті баптауында қалады.")

    heading(doc, "chapter3", new_page=True)
    heading(doc, "31")
    plain(doc, "Тұрғын нысанды толтырып, талдауға жібереді. Санат пен басымдық ұсынылғаннан кейін жүйе бақылау кодын береді. Тұрғын оны көшіре алады немесе түбіртекті жүктейді. Оператор өтінішті іздеп тауып, жұмыс мәртебесін өзгертеді. Қатар редакциялау кезінде ескірген өзгеріс қабылданбайды.")
    heading(doc, "32")
    plain(doc, "Сынақ үшін әр санаттан үш үлгі тобы бөлінді. Accuracy барлық дұрыс жауаптың үлесін, macro-F1 бес санаттың F1 көрсеткіштерінің тең салмақты орташа мәнін сипаттайды [8].")
    table(doc, 4, "Мәтінді жіктеу нәтижелері", ("Көрсеткіш", "Мәні"), [
        ("Accuracy / macro-F1", f"{DATA['accuracy']:.3f} / {DATA['macro_f1']:.3f}"),
        ("Автоматты санат берілді", f"{DATA['accepted_count']} / {DATA['test']}"),
        ("Қолмен тексеруге түсті", f"{DATA['review_count']} / {DATA['test']}"),
        ("Автоматты санаттардың ішіндегі дұрыс болжам", f"{DATA['accepted_correct']} / {DATA['accepted_count']}"),
    ], (12.1, 4.3))
    table(doc, 5, "Қателер матрицасы. Жол – нақты санат, баған – болжам", ("Санат", "Жол", "Қоқыс", "Жарық", "Су", "Жылу"), [
        (label, *values) for label, values in zip(DATA["labels"], DATA["confusion_matrix"])
    ], (5.0, 2.28, 2.28, 2.28, 2.28, 2.28))
    plain(doc, "Автоматты API тесттері және Playwright сынағы тіркеу, іздеу, сүзу, мәртебе, түбіртек, CSV және қате кезіндегі жұмысты қамтыды. Бағалау шын тұрғындардың өтініштерімен жүргізілген жоқ.")

    heading(doc, "33", new_page=True)
    plain(doc, "Жұмыс үш аптаға жоспарланды. Командадағы төрт студент зерттеу, деректер, модель, интерфейс және қорғау міндеттерін бөлісті.")
    table(doc, 6, "Жұмыс кезеңдері", ("Кезең", "Жұмыс", "Жауапты", "Мерзім"), WORK, (1.6, 7.0, 5.2, 2.6))
    table(doc, 7, "Топ мүшелерінің рөлдері", ("Студент", "Рөл", "Нақты міндет"), ROLES, (3.6, 5.0, 7.8))

    heading(doc, "34", new_page=True)
    table(doc, 8, "Қиындықтар және оларды азайту", ("Қиындық", "Шешім"), RISKS, (5.4, 11.0))
    heading(doc, "35")
    plain(doc, "Артықшылықтары – екі тілдегі мәтінді бір тәсілмен талдау, қолмен тексеру кезегін бөлек көрсету, өтініш тарихын сақтау және кілтсіз офлайн жұмыс. Аудан сызбасы мен сүзілген есеп оператордың шолу жұмысын жеңілдетеді.")
    plain(doc, "Шектеулері – жасанды дерек, сценарийлік қызметтер, шартты аудан сызбасы және жергілікті прототип деңгейіндегі қолжетімділік. Нақты қалалық маршруттау мен оператордың жұмысына әсер пилоттық ортада бөлек бағалануы керек.")

    heading(doc, "36", new_page=True)
    plain(doc, "Кафедра үшін жоба екі тілдегі мәтін жіктеуін, үлгі топтары бойынша бағалауды және деректерді жергілікті сақтауды көрсететін тәжірибелік материал. Қала тұрғыны үшін мәртебе тарихы айқын көрінеді. Қызмет басшысы сүзілген өтініштер бойынша жұмыс көлемін шола алады.")
    plain(doc, "Уақытты бағалау үшін күніне 100 өтініш алынды. Қолмен сұрыптау әр өтінішке 3 минут, автоматты санатты шолу 1 минут, қолмен тексеру 3 минут деп болжанды. Автоматты өңдеу үлесі жасанды тест нәтижесінен алынды.")
    plain(doc, f"Қолмен өңдеу – 100 × 3 = 300 минут. Прототиппен өңдеу – 100 × ({DATA['accepted_count']} / {DATA['test']} × 1 + {DATA['review_count']} / {DATA['test']} × 3) = {kz_number(WITH_TOOL)} минут. Есептік айырма – {kz_number(SAVED)} минут немесе {kz_number(SAVED / 3)}%. Бұл пилотта өлшенген уақыт емес.")
    plain(doc, "Келесі кезеңде мекеме рұқсат берген анонимдендірілген өтініштермен модельді сынау, қолмен қарау шегін калибрлеу және өңдеу уақытын өлшеу ұсынылады. Өндірістік енгізуге жеке есептік жазбалар, рөлдік қолжетімділік, HTTPS, деректерді сақтау мерзімі және қалалық қызметтермен келісілген бағыттау қажет.")

    heading(doc, "conclusion", new_page=True)
    plain(doc, "Алматының қалалық өтініштеріне арналған оқу прототипі әзірленді. Жүйе мәтінді бес санатқа бөледі, басымдық пен қызмет ұсынады және өтініштің мәртебесін бақылау коды арқылы көрсетеді. Оператор іздеу, сүзу және мәртебе тарихымен жұмыс істейді.")
    plain(doc, f"Жасанды тестте accuracy {DATA['accuracy']:.3f}, macro-F1 {DATA['macro_f1']:.3f} болды. Сенім шегі қолданылғанда {DATA['test']} мысалдың {DATA['review_count']}-сы қолмен тексеруге жіберілді. Бұл нәтиже модельдің нақты тұрғындар мәтініндегі сапасын немесе автоматты маршруттаудың дұрыстығын дәлелдемейді.")
    plain(doc, "Жобаның материалдарына веб-қосымша, жасанды деректер жиыны, бағалау есебі, пайдаланушы нұсқаулығы, осы есеп және жеті слайдтан тұратын презентация кіреді.")

    heading(doc, "references", new_page=True)
    for index, (description, url) in enumerate(SOURCES, 1):
        p = doc.add_paragraph(f"{index}. {description}", style="Report Reference")
        if url:
            p.add_run().add_break()
            p.add_run(url)

    heading(doc, "appendix", new_page=True)
    plain(doc, "Суреттер жұмыс істейтін прототиптен алынды. Суреттегі өтініштер мен кодтар оқу мақсатына арналған.")
    for index, name, caption, width in [
        (1, "submit", "Өтініш беру нысаны", 12.6),
        (2, "result", "Талдау нәтижесі және бақылау коды", 12.6),
        (3, "operator", "Оператор панелі және аудандар сызбасы", 16.2),
    ]:
        if index == 3:
            page_break(doc)
            p = doc.add_paragraph("А қосымшасының жалғасы", style="Report Cover")
            p.paragraph_format.space_after = Pt(10)
        def trim(img):
            return (max(0, img.width // 24), 0, img.width - img.width // 24, img.height)
        picture(doc, mono_image(screenshot_path(name), crop=trim), width, caption)
        doc.add_paragraph(f"А.{index}-сурет – {caption}", style="Report Caption")


def build(template, destination):
    if DATA is None:
        raise ValueError("docs/metrics.json is required for the report.")
    doc = Document(template)
    logo = None
    for paragraph in doc.paragraphs[:21]:
        for image in paragraph._p.xpath(".//a:blip"):
            logo = BytesIO(doc.part.related_parts[image.get(qn("r:embed"))].blob)
            break
        if logo:
            break
    doc._element.body.clear_content()
    for rel in list(doc.part.rels.values()):
        if rel.reltype in {RT.IMAGE, RT.HYPERLINK}:
            doc.part.drop_rel(rel.rId)
    clean_styles(doc)
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    for name in ("header", "first_page_header", "footer", "first_page_footer"):
        part = getattr(sec, name)
        part._element.clear()
        if name != "footer":
            part.add_paragraph(style="Report Break")
    footer = sec.footer.add_paragraph(style="Footer")
    field(footer, "PAGE", 2)
    settings = doc.settings.element
    existing = settings.find(qn("w:updateFields"))
    if existing is not None:
        settings.remove(existing)
    settings.insert_element_before(
        xml("updateFields", val="true"), "w:hdrShapeDefaults", "w:footnotePr", "w:endnotePr", "w:compat", "w:docVars",
    )
    doc.core_properties.title = TITLE
    doc.core_properties.subject = "Кейс-жоба бойынша есеп"
    doc.core_properties.author = ", ".join(TEAM)
    title_page(doc, logo)
    contents(doc)
    report_body(doc)
    for element in (doc.element, doc.styles.element, doc.part.numbering_part.element, sec.footer._element):
        black_ink(element)
    doc.save(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("template", type=Path)
    parser.add_argument("--output", type=Path, default=DOCS / "report.docx")
    args = parser.parse_args()
    build(args.template, args.output)
