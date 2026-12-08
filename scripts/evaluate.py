"""Generate the measured report and the document-building input."""
import json
from pathlib import Path

from smartcity.domain import CONFIDENCE_THRESHOLD
from smartcity.model import evaluate, fit_model

ROOT = Path(__file__).resolve().parents[1]


def main():
    result = evaluate(*fit_model())
    docs = ROOT / "docs"
    (docs / "metrics.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    labels = result["labels"]
    rows = ["| Нақты санат / Модель болжаған санат | " + " | ".join(labels) + " |",
            "|---|" + "---:|" * len(labels)]
    for label, counts in zip(labels, result["confusion_matrix"]):
        rows.append("| " + " | ".join([label, *map(str, counts)]) + " |")
    report = f"""# Модельді бағалау

Деректер толығымен жасанды. Модель қазақша және орысша мәтіндерді бес санатқа бөледі.

| Көрсеткіш | Нәтиже |
|---|---:|
| Жалпы мәтін | {result["total"]} |
| Оқыту мәтіні / үлгі тобы | {result["train"]} / {result["train_groups"]} |
| Тестілеу мәтіні / үлгі тобы | {result["test"]} / {result["test_groups"]} |
| Accuracy | {result["accuracy"]:.3f} |
| Macro-F1 | {result["macro_f1"]:.3f} |
| Accuracy, қазақша | {result["language_accuracy"]["kk"]:.3f} |
| Accuracy, орысша | {result["language_accuracy"]["ru"]:.3f} |
| Сенім шегінен төмен тест өтініші | {result["review_count"]} / {result["test"]} |
| Автоматты санат берілген тест өтініші | {result["accepted_count"]} / {result["test"]} |
| Автоматты санат берілгендердің ішіндегі дұрыс болжам | {result["accepted_correct"]} / {result["accepted_count"]} |
| Қолмен тексеруге түскен қате болжам | {result["review_errors"]} |

Әр санаттан сынаққа үш үлгі тобы кездейсоқ алынды. Бір үлгінің қазақша және орысша нұсқалары бірге қалдырылды. Тұқым мәні — 2026. Оқыту мен тест үлгі топтары және дәлме-дәл мәтіндері қиылыспайды. TF-IDF тек оқыту мәтіндеріне бейімделді. Символдық n-граммалар 2–5 таңбадан тұрады. Санат ықтималдығын логистикалық регрессия есептейді.

Accuracy, macro-F1 және қателер матрицасы ең ықтимал санатты барлық тест мысалына қолданып есептелді. Өтініштерді қолданбада бағыттағанда ең жоғары ықтималдық {CONFIDENCE_THRESHOLD:.2f} мәнінен төмен болса, оператор тексереді. Сенім шегі бастапқы ереже ретінде берілді, нақты өтініштердегі ыңғайлы шек әлі өлшенген жоқ.

Осы шекте модель тест өтініштерінің {result["accepted_count"] / result["test"]:.1%} үлесіне автоматты санат береді. Жалпы accuracy көрсеткіші осы үлесті білдірмейді. Мәтін санаты дәл шықса да, қызметті нақты тағайындауды бөлек тексеру керек.

## Қателер матрицасы

{chr(10).join(rows)}

Бұл бағалау тәуелсіз шаблон топтарын пайдаланса да, барлық мысал бір жасанды деректер жобасынан алынған. Нақты тұрғындардың өтініштерінде қате жазу, аралас тіл және белгісіз санаттар жиірек болуы мүмкін. Нақты өтініштерде сапа өзгеше болуы мүмкін. Көрсеткіштер тек мәтін санатын бағалайды. Басымдық, бағыттау және фото талдауы бұл метрикаларға кірмейді.

Қайта есептеу үшін жоба түбірінен `python -m scripts.evaluate` орындаңыз.
"""
    (docs / "metrics.md").write_text(report, encoding="utf-8")
    print(f"Accuracy={result['accuracy']:.3f}, macro-F1={result['macro_f1']:.3f}, review={result['review_count']}")


if __name__ == "__main__":
    main()
