# 📱 मोबाइल पर `News Market` सुनें (बिना लैपटॉप चालू रखे — बिल्कुल FREE!)

> यह गाइड बिल्कुल आसान हिंदी में है। **कोई क्रेडिट कार्ड नहीं लगता** — GitHub Pages + GitHub Actions का फ्री प्लान इस्तेमाल होता है।

## स्टेप 1: फ्री GitHub अकाउंट बनाएँ
1. अपने लैपटॉप के ब्राउज़र में खोलें: `https://github.com/signup`
2. ईमेल, पासवर्ड और अपना **username** डालकर फ्री अकाउंट बना लें (ईमेल वेरिफाई करें)।

## स्टेप 2: नई Repository बनाएँ
1. लॉगिन करने के बाद ऊपर दाएँ **`+`** बटन → **`New repository`** क्लिक करें।
2. Repository name में लिखें: **`news-market`**
3. **`Public`** चुनें *(नोट: फ्री GitHub Pages के लिए Public रखना ज़रूरी है — इसमें आपका कोई पासवर्ड या ब्रोकर लॉगिन नहीं है, सिर्फ पब्लिक न्यूज़ है)*।
4. नीचे **`Create repository`** दबाएँ।

## स्टेप 3: `News_Market` की फाइलें अपलोड करें
उस नए पेज पर **`uploading an existing file`** पर क्लिक करें और `C:\Users\Likhit Kore\Desktop\News_Market\` की ये फाइलें अपलोड कर दें:
- `news_engine.py`
- `app_server.py`
- `requirements.txt`
- `dhan_nse_map.csv`
- `.github\workflows\update_news.yml` *(अगर ब्राउज़र अपलोड में `.github` फोल्डर न दिखे, तो GitHub पर **Add file → Create new file** में नाम `.github/workflows/update_news.yml` लिखकर इसका कंटेंट पेस्ट कर दें)*

फिर नीचे **`Commit changes`** दबाएँ।

## स्टेप 4: ऑटो-अपडेट और मोबाइल लिंक चालू करें (सिर्फ 1 बार!)
1. रिपॉज़िटरी में **`Settings → Actions → General`** पर जाएँ।
   - नीचे **Workflow permissions** में **`Read and write permissions`** चुनकर **`Save`** दबाएँ।
2. **`Settings → Pages`** पर जाएँ।
   - **Branch** में **`main`**, उसके बगल में **`/docs`** चुनकर **`Save`** दबाएँ।
3. **`Actions`** टैब में जाएँ → **`Update News Market (Hourly IST)`** चुनें → **`Run workflow`** दबाकर पहली बार चलाएँ (2 मिनट रुकें)।

## स्टेप 5: मोबाइल पर ऐप जैसा लगाएँ!
1. 2–3 मिनट बाद आपके मोबाइल Chrome में यह लिंक खोलें:
   `https://<आपका-username>.github.io/news-market/`
2. Chrome के **⋮ (3 डॉट)** मेन्यू में **`Add to Home screen`** दबाएँ।
3. हो गया! अब **घर का लैपटॉप बंद हो तब भी** हर 1 घंटे (सोम–शुक्र, 8:00 AM – 4:00 PM) ताज़ा हिंदी व English खबरें अपने आप अपडेट होंगी!
