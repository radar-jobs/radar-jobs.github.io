# رادار | Radar

موقع بيجمع وظايف مصر والوطن العربي كل يوم أوتوماتيك، بالعربي والإنجليزي، ومعاه تسجيل وعدّاد للمسجلين.
**التكلفة: صفر.** الاستضافة على GitHub Pages، والتحديث اليومي على GitHub Actions، والتسجيل على Supabase (الخطة المجانية).

## الملفات
| الملف | وظيفته |
|---|---|
| `index.html` | الموقع كله (عربي/إنجليزي، فلاتر بالبلد والمجال والمدينة ونوع الشغل) |
| `config.js` | بيانات Supabase للتسجيل والعدّاد |
| `data/jobs.json` | الوظايف (فيه بيانات تجريبية لحد أول تشغيل) |
| `scripts/fetch_jobs.py` | السكربت اللي بيجيب الوظايف كل يوم |
| `.github/workflows/daily-jobs.yml` | بيشغّل السكربت كل 3 ساعات |
| `supabase.sql` | جدول المسجلين والعدّاد |

## التشغيل خطوة بخطوة

**1) ارفع المشروع على GitHub**
اعمل repo جديد (مثلاً `radar`)، وارفع فيه كل الملفات زي ما هي، ومعاها فولدر `.github`.

**2) شغّل GitHub Pages**
Settings ← Pages ← Source: *Deploy from a branch* ← Branch: `main` / `(root)` ← Save.
الموقع هيبقى على `https://USERNAME.github.io/radar/`.

**3) اسمح للـ Actions إنها تحفظ التحديثات**
Settings ← Actions ← General ← Workflow permissions ← *Read and write permissions* ← Save.

**4) مفتاح البحث المجاني (عشان وظايف LinkedIn ومصر والخليج)**
- ادخل rapidapi.com واعمل حساب، وبعدين دوّر على **JSearch** واشترك في الخطة المجانية (Basic).
- انسخ الـ `X-RapidAPI-Key`.
- في الـ repo: Settings ← Secrets and variables ← Actions ← New repository secret
  الاسم: `RAPIDAPI_KEY`، والقيمة: المفتاح.
- البحث بيلف كل 3 ساعات على المصادر المجانية. أما JSearch فبيشتغل مرة واحدة في اليوم (5 الصبح بتوقيت القاهرة، 5 طلبات) عشان يفضل جوه الحصة المجانية. لو حصتك أكبر، زوّد الساعات في `JSEARCH_HOURS` (مثلاً `3,15`).
  لو حصتك أكبر، زوّد `JSEARCH_CALLS` في ملف الـ workflow.
- من غير المفتاح، الموقع برضه هيشتغل بوظايف «عن بُعد» من Remotive وJobicy (دول مش محتاجين مفتاح).

**5) جرّب التحديث فورًا**
Actions ← *Radar jobs sweep* ← Run workflow. بعد دقيقتين البيانات التجريبية هتتشال والوظايف الحقيقية هتنزل.

**6) التسجيل والعدّاد (Supabase مجاني)**
- اعمل مشروع في supabase.com.
- SQL Editor ← الصق محتوى `supabase.sql` ← Run.
- Project Settings ← API ← انسخ الـ **Project URL** والـ **anon public key**، وحطهم في `config.js`.
- الإيميلات محمية: الزوار يقدروا يسجّلوا بس، ومحدش يقدر يقرا القايمة غيرك من لوحة Supabase (Table Editor).

## ملاحظات مهمة
- رادار ما بيسحبش من LinkedIn مباشرة، لأن ده ضد شروطهم. بيعتمد على JSearch، وده بيجمع الإعلانات العامة من Google for Jobs (منها LinkedIn وIndeed وBayt ومواقع الشركات).
- بيتحفظ عنوان الوظيفة والشركة والمكان وأهم 3 شروط بس، واللينك بيودّي للإعلان الأصلي.
- الوظايف الأقدم من 30 يوم بتتشال أوتوماتيك (تقدر تغيّر `KEEP_DAYS`).
- GitHub بيوقّف المهام المجدولة لو الـ repo فضل 60 يوم من غير نشاط. هنا السكربت بيعمل commit يومي، فهيفضل شغال.
