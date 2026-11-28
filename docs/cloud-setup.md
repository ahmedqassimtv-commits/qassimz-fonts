# ربط حساب قاسمز (Supabase) — دليل مرة واحدة

تسجيل الدخول في FONTs بيستخدم مشروع Supabase خاص بيك. المشروع مجاني، ومحتاج تعمله مرة واحدة بس، وبعدها كل جهاز تدخل عليه بياخد نفس القيمتين.

## ١. اعمل المشروع
1. افتح `supabase.com` واعمل حساب (بجوجل أو GitHub).
2. **New project**: اختار اسم (مثل `qassimz-fonts`)، وحدد كلمة مرور لقاعدة البيانات واحفظها عندك، واختار أقرب Region (Frankfurt أقرب لمصر).
3. استنى دقيقة أو دقيقتين لحد ما المشروع يخلص التجهيز.

## ٢. هات القيمتين
من صفحة المشروع: **Settings ← API**
- **Project URL** — شكله `https://xxxxxxxx.supabase.co`
- **anon public** — مفتاح طويل يبدأ بـ `eyJ...`

المفتاح ده مفتاح عام (public) ومش سر: هو مصمم يتبعت من التطبيق، والحماية بتيجي من سياسات RLS على قاعدة البيانات. المفتاح التاني **service_role** هو السر الحقيقي — متاخدهوش ومتحطهوش في أي مكان غير لوحة Supabase.

## ٣. فعّل تسجيل الدخول بالإيميل
**Authentication ← Providers ← Email**: سيب Email مفعّل.
افتح **Authentication ← Sign In / Providers** وتأكد إن **Confirm email** مفعّل (ده الافتراضي) — معناه إنك هتستلم إيميل تأكيد بعد إنشاء الحساب.

## ٤. اربط التطبيق
1. افتح FONTs ← تبويب **الخطوط**.
2. في بطاقة «اربط حسابك السحابي» الصق **Project URL** و**anon key** واضغط **حفظ**.
3. اكتب إيميلك وكلمة مرور (٦ حروف على الأقل) واضغط **إنشاء حساب**.
4. افتح إيميلك واضغط رابط التأكيد، وارجع اضغط **تسجيل الدخول**.

بعد كده التطبيق بيفضل مسجّل دخول، والجلسة محفوظة على الجهاز نفسه مقفولة بحماية ويندوز (DPAPI).

## ٥. على جهاز تاني
كرر الخطوة ٤ بس بالقيمتين نفسهم، وسجّل دخول بنفس الإيميل — مش محتاج تعمل حساب جديد.

## ملاحظات
- **الخطة المجانية**: مساحة ملفات ١ جيجا (حوالي ٢٠٠٠–٥٠٠٠ خط)، وقاعدة بيانات ٥٠٠ ميجا. كفاية جدًا للاستخدام الشخصي.
- المشروع المجاني بيتوقف مؤقتًا بعد ٧ أيام بدون أي استخدام؛ بترجع تفعّله بضغطة من لوحة Supabase.
- لو نسيت كلمة المرور، التطبيق مش فيه استرجاع لسه — استخدم **Authentication ← Users** في Supabase لإعادة تعيينها.
- مزامنة الخطوط نفسها (الرفع والتنزيل) بتتفعّل في التحديث الجاي؛ الأكواد والجداول بتاعتها بتتنزل مع نفس التحديث.

---

# Connect the QASSIMZ account (Supabase) - one-time setup

1. Create a free project at `supabase.com` (name it `qassimz-fonts`, pick the Frankfurt region).
2. In the project: **Settings → API**. Copy **Project URL** and the **anon public** key.
3. Keep **Authentication → Email** enabled and leave **Confirm email** on.
4. In FONTs → **Fonts** tab: paste the URL and the anon key into "Connect your cloud account" and press Save. Then create an account with your email, confirm the email you receive, and sign in.
5. On another machine, repeat step 4 with the same two values and the same email.

The anon key is a public client key - row level security is what protects the data. The `service_role` key is the real secret and must never leave the Supabase dashboard.
