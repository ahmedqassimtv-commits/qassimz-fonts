# ربط حساب قاسمز (Supabase) — دليل مرة واحدة

تسجيل الدخول في FONTs بيستخدم مشروع قاسمز السحابي، والمشروع مربوط جوه التطبيق نفسه. المستخدم مبيشوفش رابط ولا مفتاح: بيعمل حساب بإيميله وكلمة مرور، وكل حساب بياخد مساحته الخاصة تلقائيًا.

الدليل ده للمطوّر اللي بيسطّب المشروع مرة واحدة (أو لو حبيت تغيّر المشروع من «إعدادات الاتصال» المتقدمة).

## ١. اعمل المشروع
1. افتح `supabase.com` واعمل حساب (بجوجل أو GitHub).
2. **New project**: اختار اسم (مثل `qassimz-fonts`)، وحدد كلمة مرور لقاعدة البيانات واحفظها عندك، واختار أقرب Region (Frankfurt أقرب لمصر).
3. استنى دقيقة أو دقيقتين لحد ما المشروع يخلص التجهيز.

## ٢. شغّل ملف الجداول
افتح **SQL Editor** في لوحة Supabase، الصق محتوى `supabase/schema.sql` كله، واضغط **Run**. الملف بيعمل جدول `fonts` وسياسات RLS (كل مستخدم بيشوف صفوفه بس) وبكت التخزين `user-fonts` بنفس الحماية. شغّله مرة واحدة بس.

## ٣. المفتاح العام
من **Settings ← API** هات **Publishable key** (بيبدأ بـ `sb_publishable_`). المفتاح ده عام ومش سر، وهو محفوظ جوه التطبيق أصلًا كقيمة افتراضية. المفتاح التاني **service_role** هو السر الحقيقي — متاخدهوش ومتحطهوش في أي مكان، وميتحطش في التطبيق أبدًا.

## ٤. فعّل تسجيل الدخول بالإيميل
**Authentication ← Providers ← Email**: سيب Email مفعّل.
افتح **Authentication ← Sign In / Providers** وتأكد إن **Confirm email** مفعّل (ده الافتراضي) — معناه إنك هتستلم إيميل تأكيد بعد إنشاء الحساب.

## ٥. سجّل الدخول
1. افتح FONTs ← تبويب **الخطوط**. هتلاقي بطاقة تسجيل الدخول على طول.
2. اكتب إيميلك وكلمة مرور (٦ حروف على الأقل) واضغط **إنشاء حساب**.
3. افتح إيميلك واضغط رابط التأكيد، وارجع اضغط **تسجيل الدخول**.

بعد كده التطبيق بيفضل مسجّل دخول، والجلسة محفوظة على الجهاز نفسه مقفولة بحماية ويندوز (DPAPI). لو المشروع اتغيّر، افتح رابط **إعدادات الاتصال** تحت البطاقة وحط الرابط والمفتاح الجديد — ده الخيار المتقدم بس.

## ٦. على جهاز تاني
نزّل التطبيق، وسجّل دخول بنفس الإيميل وكلمة المرور — مش محتاج تعمل حساب جديد ولا تكتب أي مفاتيح. مكتبتك هتظهر في تبويب **الخطوط**، ومن هناك تعاين الخط أو تثبّته على الجهاز.

## ملاحظات
- **الخطة المجانية**: مساحة ملفات ١ جيجا (حوالي ٢٠٠٠–٥٠٠٠ خط)، وقاعدة بيانات ٥٠٠ ميجا. كفاية جدًا للاستخدام الشخصي.
- المشروع المجاني بيتوقف مؤقتًا بعد ٧ أيام بدون أي استخدام؛ بترجع تفعّله بضغطة من لوحة Supabase.
- لو نسيت كلمة المرور، التطبيق مش فيه استرجاع لسه — استخدم **Authentication ← Users** في Supabase لإعادة تعيينها.
- مزامنة الخطوط شغالة: زرار **رفع مكتبتي** بيرفع خطوطك مرة واحدة، وبعدها بتظهر على أي جهاز داخل بنفس الحساب. الملف بيتحمّل جوه التطبيق وبيتحقق من بصمة SHA-256 قبل التثبيت، والمعاينة بتقرأ الملف في الذاكرة بس من غير ما يتحفظ على الجهاز.

---

# Connect the QASSIMZ account (Supabase) - one-time setup

The QASSIMZ cloud project is built into the app. Users never see or type a URL or a key: they create an account with their email and password, and each account gets its own private space. This guide is for whoever installs the project once, or for overriding it later.

1. Run `supabase/schema.sql` once in the project's **SQL Editor**. It creates the `fonts` table, its row level security policies (each user sees only their own rows) and the private `user-fonts` storage bucket.
2. Keep **Authentication → Email** enabled and leave **Confirm email** on.
3. In FONTs → **Fonts** tab the sign-in card is right there: create an account, confirm the email, sign in.
4. On another machine, install the app and sign in with the same email. No keys to copy.

The publishable key (`sb_publishable_…`) is a public client key and ships inside the app; row level security is what protects the data. The `service_role` key is the real secret and must never leave the Supabase dashboard or be embedded anywhere.

The connection settings link under the card is the advanced override, for pointing the app at a different project.
