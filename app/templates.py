TEXT = {
    "CUSTOMER_NOT_REACHABLE": "We missed you. When should we try delivery again?",
    "FUTURE_DELIVERY_REQUESTED": "Which date and delivery slot would you like?",
    "ADDRESS_ISSUE": "Please share your house number and street, landmark and six-digit PIN.",
    "CUSTOMER_REFUSED": "Do you still want this order?",
    "COD_NOT_READY": "Would you like to pay online or pick another delivery slot?",
    "slot": "Which slot works for you — morning, afternoon or evening?",
    "date": "Please choose an available date from {value}.",
    "line1": "What is your house number and street?",
    "landmark": "What is the nearest landmark?",
    "pincode": "Please send a valid six-digit PIN.",
    "unserved": "We can’t deliver to that PIN. Please send another.",
    "reattempt": "Try delivery on {value}?",
    "address": "Update your address to {value}?",
    "payment-mode": "Switch to prepaid and request a payment link from Dellivery?",
    "rto": "Return this order to the sender?",
    "confirm": " Reply yes to confirm or no to change.",
    "done": "Confirmed. We’ve updated the delivery system.",
    "hold": "Request noted, still unconfirmed. Our team will check it.",
    "help": "I’m passing this to our delivery team.",
    "clarify_stop": "Do you want to stop messages or change the delivery? Reply STOP to stop messages.",
    "redirect": "I can help with delivery, payment or a return. What would you like?",
    "no_promise": "I can’t offer refunds, discounts or free delivery. Try again or return the order?",
    "close_politely": "I’ll close this chat. For help, contact {value}.",
    "opt_out": "You’re opted out. We won’t message you again.",
    "reminder": "Still need help with your delivery? Please reply here.",
    "morning": "morning",
    "afternoon": "afternoon",
    "evening": "evening",
}


# Hindi and Tamil drafts require native-speaker review before pilot rollout.
ROWS = """
CUSTOMER_NOT_REACHABLE|Delivery miss ho gayi. Dobara kab aayein?|डिलीवरी नहीं हो पाई। फिर कब आएँ?|டெலிவரி செய்ய முடியவில்லை. மீண்டும் எப்போது வரலாம்?
FUTURE_DELIVERY_REQUESTED|Kaunsi date aur slot theek hai?|कौन सी तारीख और समय ठीक रहेगा?|எந்த தேதி, நேரம் வசதியாக இருக்கும்?
ADDRESS_ISSUE|House number, gali, landmark aur 6 digit PIN bhejein.|मकान नंबर, गली, पास की निशानी और छह अंकों का पिन भेजें।|வீட்டு எண், தெரு, அருகிலுள்ள அடையாளம் மற்றும் ஆறு இலக்க அஞ்சல் குறியீட்டை அனுப்புங்கள்.
CUSTOMER_REFUSED|Kya aapko order abhi bhi chahiye?|क्या आपको अभी भी ऑर्डर चाहिए?|இந்த ஆர்டர் இன்னும் வேண்டுமா?
COD_NOT_READY|Online pay karna hai ya naya slot chahiye?|ऑनलाइन भुगतान करना है या नया समय चुनना है?|ஆன்லைனில் செலுத்த வேண்டுமா அல்லது வேறு நேரம் வேண்டுமா?
slot|Subah, dopahar ya shaam?|सुबह, दोपहर या शाम?|காலை, மதியம் அல்லது மாலை?
date|In dates mein se chunein — {value}|इन तारीखों में से चुनें — {value}|இந்த தேதிகளில் ஒன்றைத் தேர்வு செய்யுங்கள் — {value}
line1|House number aur street bhejein.|मकान नंबर और गली भेजें।|வீட்டு எண் மற்றும் தெருவை அனுப்புங்கள்.
landmark|Paas ka landmark batayein.|पास की कोई निशानी बताइए।|அருகிலுள்ள அடையாளத்தைச் சொல்லுங்கள்.
pincode|Sahi 6 digit PIN bhejein.|सही छह अंकों का पिन भेजें।|சரியான ஆறு இலக்க அஞ்சல் குறியீட்டை அனுப்புங்கள்.
unserved|Is PIN par delivery nahi hai. Doosra PIN bhejein.|इस पिन पर सेवा नहीं है। दूसरा पिन भेजें।|இந்தப் பகுதியில் சேவை இல்லை. வேறு அஞ்சல் குறியீட்டை அனுப்புங்கள்.
reattempt|{value} ko dobara aayein?|{value} को फिर आएँ?|{value} மீண்டும் வரலாமா?
address|Address {value} kar dein?|पता बदलकर {value} करें?|முகவரியை {value} என மாற்றலாமா?
payment-mode|Prepaid karke payment link mangayein?|प्रीपेड करके भुगतान लिंक मँगाएँ?|முன்பண முறைக்கு மாற்றி பணம் செலுத்தும் இணைப்பைக் கோரலாமா?
rto|Order wapas bhej dein?|ऑर्डर वापस भेज दें?|ஆர்டரைத் திருப்பி அனுப்பலாமா?
confirm| Haan ya nahi likhein.| हाँ या नहीं लिखें।| ஆம் அல்லது இல்லை எனப் பதிலளிக்கவும்.
done|Confirm ho gaya. System update kar diya hai.|पुष्टि हो गई। सिस्टम अपडेट हो गया है।|உறுதி செய்யப்பட்டது. விவரங்கள் புதுப்பிக்கப்பட்டன.
hold|Request mili, abhi confirm nahi hui. Team check karegi.|अनुरोध मिला पर पुष्टि बाकी है। टीम जाँच करेगी।|கோரிக்கை கிடைத்தது. இன்னும் உறுதியாகவில்லை. குழு சரிபார்க்கும்.
help|Hamari team madad karegi.|हमारी टीम मदद करेगी।|எங்கள் குழு உதவும்.
clarify_stop|Messages band karne hain ya delivery badalni hai? Messages band karne ke liye STOP likhein.|संदेश रोकने हैं या डिलीवरी बदलनी है? संदेश रोकने के लिए STOP लिखें।|செய்திகளை நிறுத்த வேண்டுமா அல்லது டெலிவரியை மாற்ற வேண்டுமா? செய்திகளை நிறுத்த STOP என அனுப்பவும்.
redirect|Delivery, payment ya return mein madad chahiye?|डिलीवरी, भुगतान या वापसी में मदद चाहिए?|டெலிவரி, பணம் அல்லது திருப்பி அனுப்ப உதவி வேண்டுமா?
no_promise|Refund, discount ya free delivery nahi de sakte. Dobara aayein ya return karein?|रिफंड, छूट या मुफ़्त डिलीवरी नहीं दे सकते। फिर आएँ या वापस भेजें?|பணத்தைத் திருப்பவோ சலுகை அல்லது இலவச டெலிவரி வழங்கவோ முடியாது. மீண்டும் வரவா அல்லது திருப்பி அனுப்பவா?
close_politely|Chat band kar rahe hain. Madad ke liye {value}.|चैट बंद कर रहे हैं। मदद के लिए {value}।|உரையாடலை முடிக்கிறோம். உதவிக்கு {value}.
opt_out|Ab hum message nahi bhejenge.|अब हम संदेश नहीं भेजेंगे।|இனி செய்தி அனுப்ப மாட்டோம்.
reminder|Delivery ke liye madad chahiye? Yahin reply karein.|डिलीवरी में मदद चाहिए? यहाँ जवाब दें।|டெலிவரிக்கு உதவி வேண்டுமா? இங்கே பதிலளிக்கவும்.
morning|subah|सुबह|காலை
afternoon|dopahar|दोपहर|மதியம்
evening|shaam|शाम|மாலை
"""
languages = {"en": TEXT, "hinglish": {}, "hi": {}, "ta": {}}
for line in ROWS.strip().splitlines():
    key, *translations = line.split("|")
    for lang, value in zip(["hinglish", "hi", "ta"], translations):
        languages[lang][key] = value


def msg(d, key, value=""):
    return languages[d["lang"]][key].format(value=value)


fallback = " हिंदी में भी जवाब दे सकते हैं।"
hello = {"en": "Hello! ", "hi": "नमस्ते! ", "ta": "வணக்கம்! ", "hinglish": "Namaste! "}
