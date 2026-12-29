"""Directly authored phrase-field coefficients. No corpus ingestion or fitting.

One row = (intent, positive, weak, competing). Inputs are normalized phrases.
Only the menu and descriptions were available when these entries were written.
"""
SEED = ('banking', 'kitchen|dining', 'auto|commute', 'travel')
BANK = [
 ('freeze_account','freeze|frozen|unfreeze|froze','suspend|lock','weather|freezing temperature'),
 ('routing','routing|aba number|swift code','wire','route'),
 ('pin_change','pin|passcode','reset|change my code','pinterest'),
 ('bill_due','due date|bill|bills|billing','due|owe','credit card|card payment|card bill'),
 ('pay_bill','pay my|pay a bill|make a payment|paid my|paying my','pay|payment|payments','pay day|payday|credit cards'),
 ('account_blocked','account|accounts|blocked|locked out|bank|checking|banker','restricted|denied|locked|unblock|unlock','credit|rewards|points|application|score'),
 ('interest_rate','interest rate|interest rates|apr|earning interest|annual percentage','interest','exchange rate'),
 ('min_payment','minimum payment|minimum due|minimum amount|minimum balance','minimum','limit|limits|card declined'),
 ('bill_balance','amount due|owe on|outstanding balance|outstanding bills','statement|paid off','cashback|cash back'),
 ('transfer','transfer|transfers|transferred|transferring|send money|wire money|move money|deposit','funds|money|dollars|cash','convert|conversion'),
 ('order_checks','checks|checkbook|checkbooks|cheques|cheque|chequebook','order more','check in'),
 ('balance','balance|balances|savings|overdraft|available funds|debit','how much money|have left','gift card|reward'),
 ('spending_history','spending|spent|expenses|expenditures|spend|purchases','this month|last month','vacation days'),
 ('transactions','transaction|transactions|charges|withdrawals|withdrawal|deposits','charged|activity|financial','charge my|battery|card status'),
 ('report_fraud','fraud|fraudulent|suspicious activity|unauthorized|unauthorised|dispute|suspicious charge','stolen|report|suspicious','lost card|replacement card'),
]
FOOD = [
 ('food_last','fridge|refrigerator|spoil|spoiled|go bad|shelf life|freezer|refrigerate|still good|safe to eat|food|expire|leftovers','last|fresh|good for','credit card|passport'),
 ('confirm_reservation','reservation|reservations|reserved|table for','confirm|booking|table','hotel|flight|car rental|rental car'),
 ('how_busy','busy|crowded|wait time|long is the wait|how packed|line at','wait|packed','traffic|schedule|calendar'),
 ('ingredients_list','ingredient|ingredients|flour|eggs|egg|butter|sugar|milk|chocolate|yeast|baking soda|spices','need to make|goes into|made of|oil','shopping list|grocery list'),
 ('calories','calories|calorie|caloric|kcal|carbs|carbohydrates','fat|serving',''),
 ('nutrition_info','nutrition|nutritional|nutrients|saturated fat|protein|sodium|cholesterol|fiber|dietary|vitamins|gluten','healthy|sugars',''),
 ('recipe','recipe|recipes|bake|baking|cookies|bread|cookie|pie|brownies|cake|pancakes|lasagna|soup|spaghetti|pasta|pizza|salad|sauce','how to make|how do i make|homemade|make a','coffee maker'),
 ('restaurant_reviews','reviews|stars|rated|rating|ratings|review|yelp','how good|best|people think','movie|movies|book review'),
 ('restaurant_reservation','restaurant|restaurants|diner|steakhouse|cafe|bistro|bar and grill','book a table|seat',''),
 ('meal_suggestion','eat|eating|lunch|dinner|breakfast|brunch|meal|meals|hungry|snack|chicken|beef|steak|pork|sandwich|turkey|salmon|shrimp|potatoes|rice|fish|cheese|banana|apple','dish|tonight|tomorrow night','meeting|reminder|apple pay'),
 ('restaurant_suggestion','sushi|chinese food|italian food|mexican food|thai food|burgers|burger|tacos|taco|takeout|fast food|seafood|places to eat|bite to eat','recommend|suggest|nearby','vacation|trip'),
 ('cancel_reservation','cancel my table|cancel my reservation|cancel a reservation|reservation cancelled','cancel the booking','cancel my flight'),
 ('ingredient_substitution','substitute|substitution|substitutions|instead of|alternative to|swap out','replace|replacement|use in place','card|tire|oil change'),
 ('cook_time','cook|cooking|oven|boil|boiling|baked|fry|grill|roast|microwave|degrees for','heat|temperature|how long','weather|outside'),
 ('accept_reservations','take reservations|make reservations|accept reservations|walk ins|reserve a table|book a table','reserve|tables','rental|plane'),
]
AUTO = [
 ('current_location','where am i|my location|current location|my coordinates|where are we|my position|located right now','location|located|right now','time zone|time is it'),
 ('oil_change_when','oil change|oil changed|change my oil|motor oil|oil changes|oil needs|engine oil','oil|mileage','olive oil|vegetable oil'),
 ('oil_change_how','change the oil|oil filter|car|cars|truck|vehicle|automobile|engine|motor|automotive','mechanic|garage','rental|rent|renting|hire a car|rented'),
 ('uber','uber|lyft|ride|taxi|cab|rideshare','pick me up|pick up','flight|airline'),
 ('traffic','traffic|congestion|road conditions|jam|highway|freeway|interstate|roadwork|road closures|rush hour|roads','on the way|drive|road|driving','drive space'),
 ('tire_pressure','tire|tires|tyre|tyres|psi|inflation pressure|air pressure','pressure|inflate','blood pressure'),
 ('schedule_maintenance','maintenance|tune up|servicing|service appointment|inspection|repair|mechanic','service|appointment|serviced','meeting|calendar|credit card'),
 ('gas','gas|gasoline|gas station|petrol|fuel|refuel|gallon|gallons|tank','fill up|station','gas bill'),
 ('mpg','mpg|miles per gallon|fuel economy|mileage|gas mileage','miles|economy','air miles|rewards'),
 ('distance','distance|how far|how many miles|how close|how long to get|take to get|walk from|kilometers away','away|miles from|between|to get to','flight|flying'),
 ('directions','directions|navigate|navigation|route|way to get|how do i get to|how to get to|how can i get to|take me to|gps|map','get there|fastest way|quickest|shortest','directions for|recipe'),
 ('last_maintenance','last service|last serviced|last inspection|last oil|last tune|brakes|odometer','last time|last checkup',''),
 ('gas_type','octane|unleaded|diesel|premium gas|regular gas|gas type','premium|regular',''),
 ('tire_change','flat tire|flat tyre|spare tire|lug nuts|jack up|wheel|wheels|flat on','flat|spare',''),
 ('jump_start','jump start|jumpstart|jumper cables|dead battery|jump a|jump my|car battery|jumping a|battery died','jump|battery|cables','phone battery'),
]
TRAVEL = [
 ('plug_type','plug|plugs|outlet|outlets|adapter|adapters|adaptor|voltage|electrical socket|power converter|sockets','power|charger|electricity','unplug|smart plug'),
 ('travel_notification','traveling|travelling|trip|travel|abroad|overseas|international|out of town|leaving the country|out of the country|travel notice','notify|going to|let my bank know','vacation days'),
 ('translate','translate|translation|say in|spanish|french|german|japanese|mandarin|in chinese|in italian|in russian|in portuguese|in english|in korean|in arabic|language','how do you say|word for|how to say','restaurant|restaurants|food'),
 ('flight_status','flight|flights|flying|airline|airlines|airplane|plane|airport|departure|departing|boarding|landing|layover|takeoff','delayed|on time|arrive|arrival',''),
 ('international_visa','visa|visas|passport|passports|travel documents|enter the country','entry|enter|citizen|visiting','credit card|visa card|visa balance'),
 ('timezone','timezone|timezones|time zone|time zones|time difference|local time|time is it in|time in','ahead|behind|hours difference','timer|alarm'),
 ('exchange_rate','exchange rate|exchange rates|currency|currencies|euros|yuan|yen|pesos|rupees|dollars to|dollars in|usd|gbp|eur|foreign exchange|exchange money','exchange|conversion|convert|pounds','ounces|cups|temperature|kilograms'),
 ('travel_suggestion','vacation|vacations|destination|destinations|places to visit|tourist|tourism|honeymoon|traveling to|places to go|sightseeing|getaway|holiday','visit|places|country|go for','vacation days|paid time off|holiday pay|sick days|pto'),
 ('travel_alert','travel advisory|travel advisories|travel alert|travel warnings|safe to visit|safe to go|safe to fly|travel restrictions|safe to travel','dangerous|warnings|alerts|safe','weather|storm'),
 ('vaccines','vaccine|vaccines|vaccination|vaccinations|shots|immunization|immunizations|inoculations|inoculation','shot|before going','photo'),
 ('lost_luggage','luggage|baggage|suitcase|suitcases|lost bag|lost bags|checked bag|checked bags','bags|bag|lost','card|wallet'),
 ('book_flight','fly|airfare|plane tickets|round trip|one way ticket|plane ticket|air ticket|flights to','tickets|ticket|booking','movies|movie'),
 ('book_hotel','hotel|hotels|motel|hostel|airbnb|resort|book a room|accommodation|lodging|reserve a room','stay|room|night at|nights','living room|bedroom'),
 ('carry_on','carry on|carryon|overhead bin|tsa|on board|personal item|hand luggage','allowed|backpack|bring on',''),
 ('car_rental','car rental|rental|rent a car|renting a car|rental car|rent a vehicle|rent cars|rent me a car|rent car|hire a car','rent|renting','apartment|rent payment'),
]
EDITS = [(c, row) for group in zip(BANK, FOOD, AUTO, TRAVEL, strict=True)
         for c, row in enumerate(group)]
