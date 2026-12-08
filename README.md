# atrium-plugin-elk-bledom

אינטגרציה ל-Atrium לרצועות ונורות לד זולות בבלוטות׳ (BLE GATT) מהמשפחה ELK-BLEDOM / ELK-BLE / ELK-BULB / LEDBLE / MELK. אלה הרצועות שנשלטות באפליקציות כמו duoCo Strip, Lotus Lantern או Happy Lighting.

כל רצועה נכנסת לבית כמנורה רגילה. לכן תזמונים, סצנות, תוכנית שבת, כרטיסים, העוזר והרשאות פועלים עליה כמו על כל מנורה אחרת.

## מה יש

| | |
|---|---|
| הדלקה וכיבוי | כן |
| בהירות | 1–100% |
| צבע | גוון ורוויה. הבהירות נשלחת בנפרד |
| גוון לבן | 2000–6535K. מעורבב מאדום-ירוק-כחול, כי אין לרצועות האלה שבב לבן |
| אפקטים | 22 התוכניות המובנות (קפיצה, מעבר רך, נשימה, הבהוב), ובנוסף "צבע קבוע" |
| מהירות אפקט | 0–100% |
| סדר צבעים | RGB / GRB / BRG… הגדרה של המכשיר, לרצועות שחוטים בהן הפוכים |
| כרטיס | "רצועות לד": הרצועות שבבית, חיפוש, הבהוב לזיהוי והוספה |

## הרשאות ובעלות

- **הוספה** היא פעולה של אדם. מי שלוחץ "הוספה" בכרטיס חייב הרשאת "הוספת מכשירים", והוא הבעלים של הרצועה. הוא מחליט מי עוד ישלוט בה, כמו במכשיר שצימד בעצמו.
- **פקודה** (מכרטיס, מתזמון או מהעוזר) עוברת את שער ההרשאות של הבית לפני שהיא מגיעה לאינטגרציה. היא מגיעה עם "כרטיס" לכתובת הבלוטות׳ של הרצועה הזו בלבד, ל-30 שניות.
- **הרדיו** שייך לבית. האינטגרציה רצה בכלא, בלי גישה לבלוטות׳. היא מבקשת מהבית לסרוק, ורואה רק מכשירים בשמות ELK-/MELK/LEDBLE. היא כותבת רק לרצועה שפקודה מורשית הגיעה אליה, או לרצועה שאדם בוחר עכשיו להוסיף.
- בהתקנה מאשרים שני דברים במפורש: "להוסיף מכשירים משלה" ו"לדבר בבלוטות׳ דרך הבית".

## בדיקה לפני התקנה

ערכת הבדיקות של Atrium מריצה את ההרחבה מול בית מדומה, בדיוק כמו שהבית מריץ אותה: פייתון בלי שום חבילה מותקנת, הרשאות של בעל בית, בן בית ואורח, סריקה, הבהוב, הוספה ופקודות לרצועה.

```bash
python ../atrium-backend/server/atrium/integrations/sdk/atrium_testkit.py .
# או: python -m pytest   (מריץ גם את הערכה, כש-atrium-backend נמצא לצד התיקייה)
```

ההרחבה לא צריכה שום חבילה חיצונית. אם תצטרך פעם, מצהירים עליה במניפסט, ברמה העליונה:
`"dependencies": ["somepackage>=1.0"]`. הבית מתקין אותה בזמן ההתקנה.

## התקנה

```bash
python build.py
```

הפקודה יוצרת את `dist/elk_bledom-<version>.zip`. ב-Atrium: **הגדרות ← אינטגרציות ← התקנה**, ובוחרים את הקובץ. אחר כך מוסיפים לדשבורד כרטיס "אינטגרציה ← רצועות לד".

### דרישות בבית

- Atrium בגרסה שתומכת ב-`devices` וב-`bluetooth` במניפסט, ושה-SDK שלה לא דורש httpx (מדצמבר 2026). בגרסה ישנה יותר כל פעולה של ההרחבה נכשלת.
- מתאם בלוטות׳ במחשב של הבית, BlueZ, והחבילה `bleak`. היא כבר תלות של השרת.

## הוספת רצועה

1. מחברים את הרצועה לחשמל. מנתקים כל טלפון שמחובר אליה, כי רצועה מקבלת חיבור אחד בלבד.
2. בכרטיס לוחצים **חיפוש רצועות**.
3. לוחצים **הבהוב לזיהוי** כדי לדעת איזו רצועה זו, ואז **הוספה**.
4. בדף המכשיר משנים שם וחדר. אם הצבעים יוצאים לא נכון (למשל בוחרים אדום ומקבלים ירוק), משנים את "סדר הצבעים ברצועה".

## מגבלות ידועות

- הרצועות לא מדווחות מה מצבן. הבית מציג את מה שנשלח אליהן אחרונה. אם שינו אותן מהשלט או מהאפליקציה בטלפון, הבית לא יודע על כך.
- מצב מיקרופון ומוזיקה, והטיימרים הפנימיים של הרצועה, לא נכללו. לתזמון משתמשים בתזמוני הבית.
- הפרוטוקול נלקח מתיעוד פתוח של המשפחה הזו. יש לו וריאנטים (מאפיין fff3 או ffe1, ופקודת הפעלה שונה ב-MELK). ההוספה מנסה את שני המאפיינים ושומרת את זה שעבד.

## פיתוח

```bash
python -m pytest tests
```

הבדיקות מוצאות את ה-SDK דרך `ATRIUM_SDK` או דרך תיקיית `atrium-backend` שכנה.

---

# English

An Atrium integration for cheap Bluetooth LE LED strips and bulbs: ELK-BLEDOM, ELK-BLE, ELK-BULB, LEDBLE and MELK.

## What it supports

- Each strip is an ordinary light: on/off, brightness, colour and white tone (mixed from RGB).
- 22 built-in effects plus effect speed.
- A per-device colour-order setting.
- A dashboard card to find, identify and add strips.

## Permissions

- **Adding a strip** is a person's act. It needs the *add devices* permission, and that person owns the strip.
- **Commands** pass the house's permission gate first. Each one arrives with a short-lived ticket for that strip's address only.
- **The radio stays with the house.** The integration runs jailed and asks the house to scan and write. Scans are filtered to the names the manifest declares.

## Build

Run `python build.py` and install the zip from Settings → Integrations.

## Requirements

The house needs a Bluetooth adapter, BlueZ and `bleak`.
