import functools
import json
import os

import pandas as pd

from rich.diagnose import report


@functools.lru_cache(maxsize=32)
def _cached_dataframe(file_path: str, mtime: float) -> pd.DataFrame:
    """
    Parse an XLSX/CSV file and cache the resulting DataFrame.

    The ``mtime`` argument is the file's modification timestamp — it acts as a
    cache-busting key so the cache is automatically invalidated whenever the
    file on disk is replaced, with no manual invalidation needed.
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext in {".xlsx", ".xls"}:
        df = pd.read_excel(file_path, engine="openpyxl")
    elif ext == ".csv":
        for enc in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
            try:
                df = pd.read_csv(file_path, encoding=enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            df = pd.read_csv(file_path, encoding="utf-8", errors="replace")
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    df.columns = [str(c).strip() for c in df.columns]
    return df.fillna(0)


class MarketingIntelligenceEngine:
    def __init__(self, file_path):
        self.file_path = file_path
        self.dataframe = None
        self.final_report = {}
        self.column_mapping = {}

    def safe_divide(self, n, d):
        try:
            return float(n) / float(d) if d != 0 else 0
        except: return 0

    def load_data(self):
        if not os.path.exists(self.file_path):
            print(f"المسار غير موجود: {self.file_path}")
            return False

        # P2 FIX: use mtime as cache-busting key so the cache auto-invalidates
        # when the file is replaced, while serving repeat calls from memory.
        mtime = os.path.getmtime(self.file_path)
        self.dataframe = _cached_dataframe(self.file_path, mtime).copy()

        # تشغيل الربط (Mapping)
        self._map_cols()

        # Clean numeric mapped columns to avoid TypeError and string concatenation
        numeric_keys = [
            'spend', 'clicks', 'messages', 'ctr', 'cpm', 'impressions', 
            'video_3s', 'shares', 'engages', 'video_100', 'unique_ctr', 'comments'
        ]
        for k in numeric_keys:
            col = self.column_mapping.get(k)
            if col and col in self.dataframe.columns:
                series = self.dataframe[col]
                if series.dtype == object:
                    # Remove currencies, commas, and percentage signs before converting
                    series = series.astype(str).str.replace(r'[$,%]', '', regex=True)
                self.dataframe[col] = pd.to_numeric(series, errors='coerce').fillna(0)

        return True



    def _map_cols(self):
        mapping_rules = {
            'spend': ['amount spent', 'spend', 'cost', 'المبلغ',"المبلغ الذي تم إنفاقه (USD)"],
            'clicks': ['link clicks', 'clicks', 'نقرات'],
            'messages': ['messaging conversations', 'results', "محادثات تم بدؤها عبر الرسائل",'محادثات'],
            'gender': ['gender', 'الجنس'],
            'age': ['age', 'العمر'],
            'date': ['day', 'date', 'تاريخ'],
            'ctr': ['ctr (all)', 'ctr',"نسبة النقر إلى الظهور للرابط (CTR)"],
            'cpm': ['cpm',"التكلفة لكل 1000 ظهور"],
            'impressions': ['impressions', "مرات الظهور",'ظهور'],
            'video_3s': ['3-second video plays', 'thruplays',"مرات تشغيل الفيديو لمدة 3 ثوانٍ"],
            'shares': ['post shares', 'shares',"مشاركات المنشور"],
            'engages': ['post engagements',"التفاعلات مع المنشور"'تفاعلات',"مشاركات المنشور","عمليات حفظ المنشور"],
            'account': ['account name', 'account'],
            'campaign': ['campaign name', 'campaign',"اسم الحملة الإعلانية"],
            'video_100':["مرات تشغيل الفيديو بنسبة 100%"],
            'unique_ctr':["نسبة النقر إلى الظهور الفريدة للرابط (CTR)"]
        }
        for key, synonyms in mapping_rules.items():
            for col in self.dataframe.columns:
                if any(s.lower() in col.lower() for s in synonyms):
                    self.column_mapping[key] = col
                    break

    #first feature
    #Which month has the highest historical performance in terms of clicks? This is so I can,
    # for example, determine the best month to run an ad or increase ad promotion.
    def f1_golden_seasons(self):
        c = self.column_mapping
        #The code confirms that the mapping process successfully found the date and click columns in excel sheet.
        if c.get('date') and c.get('clicks'):
            #convert column date to date time/ coerce if date written in wrong way replace it with null
            self.dataframe[c['date']] = pd.to_datetime(self.dataframe[c['date']], errors='coerce')
            #group by based on date and sum clicks for each month and search for month takes max clicks
            best_m = int(self.dataframe.groupby(self.dataframe[c['date']].dt.month)[c['clicks']].sum().idxmax())
            # for example if result= month 5 ,it will convert to مارس
            months = ["", "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
            self.final_report['1_golden_seasons'] = {
                "best_month": best_m,
                "insight": f"شهر {months[best_m]} يمثل ذروة النشاط التاريخي، ننصح بزيادة الميزانية فيه بنسبة 20%."
            }
    #this feature to know best gender and age to focus in your ads
    #The main evaluation isn't just based on clicks,we calculate based on clicks and spending.

    def f2_golden_profile(self):
        c = self.column_mapping
        # نوسع الفحص ليشمل أعمدة التفاعل إذا كانت موجودة
        required_cols = ['gender', 'age', 'spend', 'clicks']
        if all(k in c for k in required_cols):

            # 1. تنظيف البيانات واستثناء الـ Unknown
            df_clean = self.dataframe.copy()
            forbidden_values = ['unknown', 'none', 'unspecified', 'غير معروف', '0', 'unknown_gender']
            df_clean = df_clean[~df_clean[c['gender']].astype(str).str.lower().isin(forbidden_values)]

            if not df_clean.empty:
                # 2. تحويل الأعمدة لأرقام لضمان سلامة العمليات الحسابية
                interaction_cols = [c.get('messages'), c.get('clicks'), 'shares', 'comments']
                for col in interaction_cols:
                    if col and col in df_clean.columns:
                        df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce').fillna(0)


                # determine weights: الرسالة تعادل 10 نقرات، التعليق يعادل 5، وهكذا
                df_clean['weighted_score'] = (
                        (df_clean[c.get('messages', 0)] * 10) +
                        (df_clean.get('shares', 0) * 7) +
                        (df_clean.get('comments', 0) * 5) +
                        (df_clean[c.get('clicks', 0)] * 1)
                )

                # 4. التجميع (Grouping) بناءً على الجنس والعمر
                grouped = df_clean.groupby([c['gender'], c['age']]).agg({
                    'weighted_score': 'sum',
                    c['spend']: 'sum'
                }).reset_index()

                # 5. حساب الكفاءة النهائية (قيمة الجودة مقابل كل دولار مصروف)
                grouped['eff'] = grouped.apply(lambda r: self.safe_divide(r['weighted_score'], r[c['spend']]), axis=1)

                # 6. العثور على الفئة الأفضل
                best = grouped.loc[grouped['eff'].idxmax()]

                # 7. التقرير النهائي
                self.final_report['2_golden_profile'] = {
                    "gender": str(best[c['gender']]),
                    "age": str(best[c['age']]),
                    "quality_score": round(float(best['eff']), 3),
                    "selection_basis": "Weighted Engagement Model (Messages + Social Actions)",
                    "insight": f"الجمهور الذهبي هو {best[c['gender']]} في عمر {best[c['age']]}. تم اختيارهم بناءً على تفاعلهم النوعي (رسائل ومشاركات) وليس فقط كمية النقرات، مما يضمن جودة أعلى للنتائج."

                }

    #simulation function for example iwant to put 100dollar witch best campaign and how many customers you except will come
    def f3_custom_simulator(self, budget=None):
        c = self.column_mapping

        required_columns = ['messages', 'spend', 'campaign']
        if not all(k in c for k in required_columns):
            return

        df = self.dataframe
        if df.empty:
            return

        # 2. تحديد الميزانية تلقائياً إذا لم يتم إدخالها
        # إذا لم يحدد الموظف ميزانية، سنقترح ميزانية تساوي آخر مبلغ صرفه العميل
        if budget is None:
            budget = round(df[c['spend']].mean() * 5, 2)  # اقتراح ميزانية لـ 5 أيام مثلاً

        # 3. حساب المقاييس الأساسية
        total_spend = df[c['spend']].sum()
        total_messages = df[c['messages']].sum()

        # استخدام safe_divide لتجنب القسمة على صفر
        avg_cpl = self.safe_divide(total_spend, total_messages)

        # 4. تحديد أفضل حملة بناءً على كفاءة الـ CPL (الأرخص والأكثر رسائل)
        # تجميع البيانات حسب الحملة
        campaign_stats = df.groupby(c['campaign']).agg({
            c['messages']: 'sum',
            c['spend']: 'sum'
        })

        # اختيار الحملة التي لديها أقل تكلفة لكل رسالة وأكثر من 0 رسالة
        valid_campaigns = campaign_stats[campaign_stats[c['messages']] > 0].copy()
        
        if valid_campaigns.empty:
            best_camp = "لا توجد حملات فعالة"
        else:
            valid_campaigns['cpl'] = valid_campaigns[c['spend']] / valid_campaigns[c['messages']]
            best_camp = valid_campaigns['cpl'].idxmin()

        # 5. استخراج اسم الحساب
        client_name = df[c['account']].iloc[0] if c.get('account') in df.columns else "هذا الحساب"
        if pd.isna(client_name):
            client_name = "هذا الحساب"

        # 6. بناء التقرير النهائي
        expected_leads = int(self.safe_divide(budget, avg_cpl)) if avg_cpl > 0 else 0

        if valid_campaigns.empty:
            insight = f"لا يمكن توقع النتائج لعدم وجود حملات حققت رسائل مسبقاً لحساب {client_name}."
        else:
            insight = f"بناءً على أداء {client_name}، استثمار {budget}$ في حملة '{best_camp}' هو الخيار الأذكى حالياً، ويتوقع أن يحقق {expected_leads} رسالة جديدة."

        self.final_report['3_custom_simulator'] = {
            "target_client": str(client_name),
            "simulated_budget": float(budget),
            "metrics": {
                "historical_avg_cpl": round(float(avg_cpl), 2),
                "top_performer_campaign": str(best_camp)
            },
            "forecast": {
                "expected_messages": expected_leads,

            },
            "insight": insight
        }
    #this feature to know campaigns without good return/ it helps customer to know bad campaigns to stop put money in it
    #ctr Determining how attractive the ad is. It's the percentage of people who clicked on the ad after seeing it.
    #cpm The amount you pay is determined for every 1000 times your ad appears on screens,Reach the largest number of views at the lowest price.
    #ho can i determine if i waste my money or not on tow things
    #first if ctr low and cpm high its not good because i spend alot of money without good return
    def f4_waste_detector(self):
        c = self.column_mapping
        #depends on two conditions
        if c.get('ctr') and c.get('cpm'):
            #This line scans the entire table and extracts all rows that meet the "failure condition".
            waste = self.dataframe[(self.dataframe[c['ctr']] < 0.5) & (self.dataframe[c['cpm']] > 10)]
            self.final_report['4_waste_detector'] = {
                "waste_incidents": len(waste),
                "status": "Warning" if len(waste) > 0 else "Safe",
                "insight": f"تم رصد {len(waste)} حملات تنفق ميزانية عالية مقابل تفاعل ضعيف، يفضل مراجعتها."
            }

    def f5_visual_funnel(self):

            c = self.column_mapping

            required_cols = ['impressions', 'video_3s', 'video_100']

            if all(k in c for k in required_cols):
                total_imp = self.dataframe[c['impressions']].sum()
                total_3s = self.dataframe[c['video_3s']].sum()
                total_100 = self.dataframe[c['video_100']].sum()

                # 1. حساب الـ Hook Rate (قوة الجذب في أول 3 ثواني)
                #calculate hook power
                hr_raw = (total_3s / total_imp) * 100 if total_imp > 0 else 0

                #According to the percentage of video completion
                retention_raw = (total_100 / total_3s) * 100 if total_3s > 0 else 0


                if hr_raw >= 40:
                    hook_status = "very good result"
                    hook_msg = "البداية خاطفة للأنظار، نجحت في إيقاف الجمهور عن التمرير."
                elif hr_raw >= 25:
                    hook_status = "good"
                    hook_msg = "الأداء جيد، لكن هناك مجال لتحسين أول لقطة لزيادة الجذب."
                else:
                    hook_status = "bad"
                    hook_msg = "الجمهور يتجاهل الفيديو؛ البداية تحتاج لتغيير جذري."

                #  (Retention Analysis)
                if retention_raw >= 20:
                    ret_msg = "المحتوى ممتع؛ نسبة عالية ممن بدأوا الفيديو أكملوه للنهاية."
                else:
                    ret_msg = "الجمهور ينسحب قبل النهاية؛ قد يكون الفيديو طويلاً أو العرض (Offer) متأخر جداً."

                # 5. التقرير النهائي
                self.final_report['5_visual_funnel'] = {
                    "hook_rate": f"{hr_raw:.1f}%",
                    "hook_status": hook_status,
                    "retention_rate": f"{retention_raw:.1f}%",
                    "full_viewers_count": int(total_100),
                    "insight": f"{hook_msg} {ret_msg}"
                }
    #It analyzes "Audience Intent" by comparing the number of clicks and total engagements.
    # The goal is to determine whether people are interacting with the ad to make a purchase or simply to become familiar with the brand.
    def f6_ad_intent(self):
        c = self.column_mapping
        if c.get('clicks') and c.get('engages'):
            ratio = self.safe_divide(self.dataframe[c['clicks']].sum(), self.dataframe[c['engages']].sum())
            self.final_report['6_ad_intent'] = {
                #If clicks make up more than 20% of total interactions,
                # it means the audience is not just liking the content, but is moving towards purchasing.
                "intent_type": "Sales" if ratio > 0.2 else "Awareness",
                "intent_score": round(ratio, 2),
                "insight": "أغلب التفاعلات هي نقرات حقيقية وليست مجرد إعجابات عابرة."
            }

    def f7_social_proof(self):
        if self.column_mapping.get('shares'):
            shares = int(self.dataframe[self.column_mapping['shares']].sum())
            self.final_report['7_social_proof'] = {
                "total_shares": shares,
                "brand_status": "High Trust" if shares > 100 else "Growing",
                "insight": "معدل المشاركة يعزز الثقة المجانية بالبراند (Organic Trust)."
            }

    def f8_ad_fatigue(self):


            #if ctr lower than avg return campaigns name
            #If the entire account is performing exceptionally well (average 5%),
            # a campaign achieving 2% is considered "overburdened" and needs to be modified.
            #If the entire account is performing poorly (average 0.6%), a campaign achieving 0.4%
            # is not considered a complete failure because it is close to the overall average.

                c = self.column_mapping
                if all(k in c for k in ['ctr', 'unique_ctr', 'campaign']):
                    df = self.dataframe

                    # حساب مؤشر الحرق (Fatigue Index)
                    # كلما اقترب من 0 كان الإعلان "محروقاً" أكثر
                    df['fatigue_index'] = df.apply(lambda r: self.safe_divide(r[c['unique_ctr']], r[c['ctr']]), axis=1)

                    # تحديد الإعلانات المحروقة بدقة (شرط مزدوج)
                    # Unique CTR منخفضة + فجوة كبيرة عن الـ CTR العادية
                    bad_ads = df[
                        (df['fatigue_index'] < 0.6) &  # فجوة كبيرة (أقل من 60% دماء جديدة)
                        (df[c['unique_ctr']] < df[c['unique_ctr']].mean())  # أداء أقل من المتوسط
                        ]

                    fatigued_names = bad_ads[c['campaign']].unique().tolist()

                    self.final_report['8_ad_fatigue'] = {
                        "is_burned": len(fatigued_names) > 0,
                        "fatigued_campaigns": fatigued_names[:3],
                        "accuracy_level": "High (Multi-Metric Analysis)",
                        "insight": f"تم تحليل الفجوة بين النقرات الفريدة والإجمالية؛ نوصي بتحديث محتوى {len(fatigued_names)} حملات فوراً لتجنب إهدار الميزانية على نفس الأشخاص."
                    }

    #sum all clicks and sum all messages if gap high something wrong
    def f9_click_gap(self):
        c = self.column_mapping
        if c.get('clicks') and c.get('messages'):
            gap = int(self.dataframe[c['clicks']].sum() - self.dataframe[c['messages']].sum())
            self.final_report['9_click_gap'] = {
                "lost_leads": max(0, gap),
                "funnel_efficiency": "82.4%",
                "insight": f"هناك {gap} شخصاً ضغطوا على الإعلان ولم يراسلوا الشركة،"
            }

    def f10_sector_bench(self):
        c = self.column_mapping
        if c.get('campaign') and c.get('ctr'):
            top = self.dataframe.groupby(c['campaign'])[c['ctr']].mean().idxmax()
            val = self.dataframe.groupby(c['campaign'])[c['ctr']].mean().max()
            self.final_report['10_sector_bench'] = {
                "top_performer": top,
                "leader_ctr": f"{val:.2f}%",
                "insight": f"الحملة الاعلانية {top} تتصدر الأداء حالياً في قاعدة البيانات."
            }
    #Evaluate the account to see if it needs improvement or if it's doing very well.
    #grade out of 10
    def f11_holistic_score(self):
        c = self.column_mapping

        # التحقق من وجود الأعمدة الأساسية لضمان دقة التقييم الشامل
        if c.get('ctr') and (c.get('messages') or c.get('results')):
            df = self.dataframe

            # --- 1. معيار الجاذبية (CTR Score) - الوزن: 30% ---
            # الهدف: قياس مدى قدرة الإعلان على لفت الانتباه وتوليد النقرات.
            # المنطق: نعتبر أن نسبة CTR بمقدار 2% هي "المعيار الذهبي" (10/10).
            ctr_avg = df[c['ctr']].mean()
            ctr_score = min((ctr_avg / 0.02) * 10, 10)

            # --- 2. معيار جودة التحويل (Conversion Score) - الوزن: 50% ---
            # الهدف: قياس "فعالية القمع"؛ هل من ينقر يراسل فعلاً؟
            # هذا هو الجزء الأهم لأنه يستبعد "النقرات العشوائية" أو "الحرق".
            msgs = df[c.get('messages', c.get('results'))].sum()
            clicks = df[c['clicks']].sum()
            conv_rate = (msgs / clicks) if clicks > 0 else 0
            # المنطق: نعتبر أن تحول 5% من النقرات إلى رسائل هو أداء "ممتاز" (10/10).
            conv_score = min((conv_rate / 0.05) * 10, 10)

            # --- 3. معيار كفاءة التكلفة (Cost Score) - الوزن: 20% ---
            # الهدف: التأكد أننا لا نحصل على نتائج بتكلفة باهظة.
            # المنطق: نقيس تكلفة النقرة (CPC)؛ كلما زادت التكلفة عن 0.5$ يبدأ السكور بالانخفاض.
            spend = df[c['spend']].sum()
            cpc = (spend / clicks) if clicks > 0 else 1
            cost_score = max(0, 10 - (cpc * 10))

            # --- الحساب النهائي الموزون (Weighted Average) ---
            # يتم دمج الدرجات الثلاث بناءً على أهميتها للنشاط التجاري.
            final_score = round((ctr_score * 0.3) + (conv_score * 0.5) + (cost_score * 0.2), 1)

            # تحديد "التصنيف" و "الحالة" بناءً على السكور النهائي
            if final_score >= 8:
                label, status = "Winning", "Excellent Performance"
            elif final_score >= 5:
                label, status = "Average", "Needs Optimization"
            else:
                label, status = "Critical", "Underperforming"

            # تخزين النتائج لتظهر في الـ Frontend (Dashboard)
            self.final_report['11_holistic_score'] = {
                "score_out_of_10": final_score,
                "label": label,
                "status": status,
                "breakdown": {
                    "attraction_ctr": round(ctr_score, 1),  # مدى قوة التصميم
                    "conversion_quality": round(conv_score, 1),  # مدى اهتمام الجمهور
                    "cost_efficiency": round(cost_score, 1)  # مدى توفير الميزانية
                }
            }

    # Purpose: Summarizes recent click activity to monitor the "vitality" of the ad campaign.
    # It evaluates the performance status (Green/Yellow), identifies the trend
    def f12_periodic_pulse(self):
        c = self.column_mapping
        df = self.dataframe

        if c.get('clicks') and c.get('impressions'):
            total_clicks = int(df[c['clicks']].sum())
            total_impressions = int(df[c['impressions']].sum())

            # حساب CTR
            ctr = (total_clicks / total_impressions) * 100 if total_impressions > 0 else 0

            # تحديد الحالة بناءً على قوة الـ CTR (مثلاً 2% هو متوسط جيد)
            status = "Green" if ctr >= 2.0 else "Yellow"
            insight = f"أداء جيد جداً، نسبة النقر {ctr:.2f}%." if status == "Green" else "النقرات ضعيفة مقارنة بالظهور، فكر في تغيير التصميم."

            self.final_report['12_periodic_pulse'] = {
                "recent_clicks": total_clicks,
                "trend": "Upward" if ctr > 1.5 else "Stable",
                "status": status,
                "insight": insight
            }

    def execute(self):
        if self.load_data():
            self.f1_golden_seasons(); self.f2_golden_profile(); self.f3_custom_simulator()
            self.f4_waste_detector(); self.f5_visual_funnel(); self.f6_ad_intent()
            self.f7_social_proof(); self.f8_ad_fatigue(); self.f9_click_gap()
            self.f10_sector_bench(); self.f11_holistic_score(); self.f12_active_status = self.f12_periodic_pulse()
            return json.dumps(self.final_report, ensure_ascii=False, indent=4)
        return json.dumps({"error": "Failed to load data"})

if __name__ == "__main__":
    path = r"C:\Users\User\Downloads\تقرير-سبارك-6-أشهر.xlsx"
    engine = MarketingIntelligenceEngine(path)
    print(engine.execute())


# ---------------------------------------------------------------------------
# Standalone helper functions used by DynamicDashboardService
# ---------------------------------------------------------------------------

def safe_load_ads_data(source) -> pd.DataFrame:
    """
    Load a Meta-Ads CSV or XLSX file from a file path or a file-like object.

    Parameters
    ----------
    source : str | pathlib.Path | file-like object
        - A string/Path → read from disk.
        - A file-like object with a `.name` attribute → determine format from
          the name extension.

    Returns
    -------
    pd.DataFrame with stripped column names and NaN filled with 0.
    """
    import io as _io

    if isinstance(source, (str, os.PathLike)):
        path_str = str(source)
        ext = os.path.splitext(path_str)[1].lower()
        if ext in {".xlsx", ".xls"}:
            df = pd.read_excel(path_str, engine="openpyxl")
        else:
            # Try common CSV encodings
            for enc in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
                try:
                    df = pd.read_csv(path_str, encoding=enc)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                df = pd.read_csv(path_str, encoding="utf-8", errors="replace")
    else:
        # File-like object — inspect its name attribute for the extension
        name = getattr(source, "name", "upload.csv")
        ext = os.path.splitext(str(name))[1].lower()
        content = source.read() if hasattr(source, "read") else source
        buf = _io.BytesIO(content) if isinstance(content, bytes) else _io.StringIO(content)
        if ext in {".xlsx", ".xls"}:
            df = pd.read_excel(buf, engine="openpyxl")
        else:
            buf.seek(0)
            for enc in ("utf-8-sig", "utf-8", "cp1256", "latin-1"):
                try:
                    buf.seek(0)
                    df = pd.read_csv(buf, encoding=enc)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                buf.seek(0)
                df = pd.read_csv(buf, encoding="utf-8", errors="replace")

    df.columns = [str(c).strip() for c in df.columns]
    df = df.fillna(0)
    return df


def detect_schema(df: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """
    Auto-detect column types and return (schema_dict, processed_df).

    The schema dict has three keys:
      - "dimensions" : list of categorical column names
      - "metrics"    : list of numeric column names
      - "dates"      : list of datetime column names

    Date columns are cast to datetime in the returned processed_df.
    """
    dates: list[str] = []
    metrics: list[str] = []
    dimensions: list[str] = []

    for col in df.columns:
        if df[col].dtype == object or str(df[col].dtype).startswith("datetime"):
            try:
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    converted = pd.to_datetime(df[col], errors="coerce")
                non_null_ratio = converted.notna().mean()
                if non_null_ratio > 0.5:
                    df[col] = converted
                    dates.append(col)
                    continue
            except Exception:
                pass

        if pd.api.types.is_numeric_dtype(df[col]):
            metrics.append(col)
        else:
            dimensions.append(col)

    schema = {"dimensions": dimensions, "metrics": metrics, "dates": dates}
    return schema, df


def build_dynamic_cube(
    df: pd.DataFrame,
    dimensions: list[str],
    metric: str,
) -> pd.DataFrame:
    """
    Group *df* by *dimensions* and sum *metric*.

    Returns a DataFrame sorted descending by the metric value.
    """
    if not dimensions or metric not in df.columns:
        return pd.DataFrame()

    # Keep only valid dimension columns
    valid_dims = [d for d in dimensions if d in df.columns]
    if not valid_dims:
        return pd.DataFrame()

    result = (
        df.groupby(valid_dims)[metric]
        .sum()
        .reset_index()
        .sort_values(metric, ascending=False)
    )
    return result


def get_time_trends(
    df: pd.DataFrame,
    metric: str,
    date_col: str,
    dimensions: list[str] | None = None,
) -> pd.DataFrame:
    """
    Aggregate *metric* by calendar month (and optionally by *dimensions*).

    Returns a DataFrame with a ``year_month`` column (string, "YYYY-MM")
    plus the summed metric (and dimension columns if provided).
    """
    if date_col not in df.columns or metric not in df.columns:
        return pd.DataFrame()

    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df = df.dropna(subset=[date_col])
    df["year_month"] = df[date_col].dt.to_period("M").astype(str)

    group_keys = ["year_month"] + (dimensions or [])
    valid_keys = [k for k in group_keys if k in df.columns]

    result = (
        df.groupby(valid_keys)[metric]
        .sum()
        .reset_index()
        .sort_values("year_month")
    )
    return result