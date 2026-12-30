"""Curated classes of English words. Closed classes extended on labeled development data."""

COUNTRIES = """
afghanistan|albania|algeria|andorra|angola|antigua and barbuda|argentina|armenia|australia|austria|azerbaijan|
bahamas|bahrain|bangladesh|barbados|belarus|belgium|belize|benin|bhutan|bolivia|bosnia and herzegovina|botswana|
brazil|brunei|bulgaria|burkina faso|burundi|cambodia|cameroon|canada|cape verde|central african republic|chad|
chile|china|colombia|comoros|democratic republic of the congo|republic of the congo|congo|costa rica|
ivory coast|côte d'ivoire|croatia|cuba|cyprus|czech republic|czechia|denmark|djibouti|dominica|dominican republic|
east timor|timor-leste|ecuador|egypt|el salvador|equatorial guinea|eritrea|estonia|ethiopia|fiji|finland|france|
gabon|gambia|germany|ghana|greece|grenada|guatemala|guinea-bissau|guinea|guyana|haiti|honduras|hungary|
iceland|india|indonesia|iran|iraq|ireland|israel|italy|jamaica|japan|jordan|kazakhstan|kenya|kiribati|north korea|
south korea|kuwait|kyrgyzstan|laos|latvia|lebanon|lesotho|liberia|libya|liechtenstein|lithuania|luxembourg|
madagascar|malawi|malaysia|maldives|mali|malta|marshall islands|mauritania|mauritius|mexico|micronesia|moldova|
monaco|mongolia|montenegro|morocco|mozambique|myanmar|burma|namibia|nauru|nepal|netherlands|new zealand|
nicaragua|niger|nigeria|norway|oman|pakistan|palau|palestine|panama|papua new guinea|paraguay|peru|
philippines|poland|portugal|qatar|romania|russia|rwanda|saint kitts and nevis|saint lucia|
saint vincent and the grenadines|samoa|san marino|sao tome and principe|saudi arabia|senegal|serbia|
serbia and montenegro|seychelles|sierra leone|singapore|slovakia|slovenia|solomon islands|somalia|south africa|
south sudan|spain|sri lanka|sudan|suriname|swaziland|eswatini|sweden|switzerland|syria|taiwan|tajikistan|
tanzania|thailand|togo|tonga|trinidad and tobago|tunisia|turkey|turkmenistan|tuvalu|uganda|ukraine|
united arab emirates|united kingdom|united states of america|united states|uruguay|uzbekistan|vanuatu|
vatican city|vatican|venezuela|vietnam|yemen|zambia|zimbabwe|macedonia|north macedonia|kosovo|
american samoa|anguilla|antarctica|aruba|bermuda|bouvet island|british indian ocean territory|
british virgin islands|cayman islands|christmas island|cocos islands|cook islands|england|falkland islands|
faroe islands|french guiana|french polynesia|french southern territories|gibraltar|greenland|guadeloupe|
guam|guernsey|hong kong|isle of man|jersey|macao|macau|martinique|mayotte|montserrat|netherlands antilles|
new caledonia|niue|norfolk island|northern mariana islands|pitcairn|puerto rico|reunion|réunion|saint helena|
saint pierre and miquelon|scotland|svalbard and jan mayen|tokelau|turks and caicos islands|us virgin islands|
wallis and futuna|western sahara|åland islands|åland|wales|great britain|usa|uk
""".strip().replace('\n','')

STATES = (
    'alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|'
    'illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|'
    'missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york|north carolina|north dakota|'
    'ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|'
    'virginia|washington|west virginia|wisconsin|wyoming|district of columbia')
CODES = ('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY '
         'NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC AS FM GU MH MP PR PW VI AA AE AP').split()

REL = ('within walking distance|within the same area|in the neighborhood|in the neighbourhood|in the area|'
       'close by|close-by|close|not far|far away|faraway|far|nearby|near|neighboring|neighbouring|nearest|closest')
WEATHER = {
    'condition_description': ('stormy|storm|foggy|fog|rainy|rain|raining|humidity|humid|hail|hailstorm|sunny|sun|'
                              'blizzard|snowy|snow|snowing|overcast|cloudy|cloud|windy|wind|drizzle|sleet|'
                              'hurricane|thunderstorm|mist|clear|dry|wet|sunshine|precipitation'),
    'condition_temperature':'cold|colder|coldest|cool|cooler|chillier|chilly|freezing|warm|warmer|hot|hotter|temperate|mild',
    'current_location':'here|current location|current position|current spot|current place',
    'spatial_relation':REL,
}
DINING = {
    'cuisine': ('american|chinese|mediterranean|japanese|mexican|french|italian|indian|turkish|greek|korean|thai|'
                'eastern european|european|creole|jewish|gluten free|gluten-free|halal|kosher|vegetarian|vegan|'
                'eastern|tatar|sundanese|souvlaki|bougatsa|cuban|vietnamese|german|australian|brazilian|spanish|'
                'english|kurdish|kashmiri|pakistani|african|ethiopian|north african|cajun|southern|barbecue|'
                'middle eastern|caribbean|russian|jain|polish|scottish|british|asian|organic|low carb|healthy'),
    'restaurant_type':('restaurant|pub|bar|brasserie|gastropub|oyster bar|tavern|taverna|bistro|diner|bakery|'
                       'churrascaria|coffeehouse|coffee shop|delicatessen|deli|food truck|joint|osteria|pizzeria|'
                       'steakhouse|tea house|cafe|café|cafeteria|buffet|fast food restaurant|nightclub|'
                       'trattoria|sushi bar|brewpub|bar and grill|wine bar|roadhouse|eatery|restaurant chain|'
                       'saloon|inn|bakehouse|pizza place|grill|cocktail bar|sandwich shop|sports bar|coffee house'),
    'sort':'top-rated|top rated|highly rated|best|finest|popular|most popular|nearest|cheapest|highest rated',
    'facility':'outdoor|indoor|parking|pool|spa|patio|wifi|terrace|barbecue pit|rooftop|smoking|non-smoking',
    'served_dish':'noodle|noodles|seafood|pasta|salade|salad|steak|sushi|tacos|pizza|hamburger|burger|lobster|sandwich|soup',
    'spatial_relation':REL.replace('|nearest',''),
}
SCREEN = {
    'movie_type':'movies|animated movies|films|animated films',
    'object_location_type':'cinema|movie theatre|movie theater|movie house|multiplex',
    'object_type':'movie schedule|movie schedules|movie times|times|schedule|showtimes|show times',
    'spatial_relation':'close by|closest|nearest|in the area|in the neighborhood|in the neighbourhood|nearby',
}
WORK = ('movie|book|novel|game|video game|television show|tv show|tv series|television series|show|trailer|album|'
        'song|picture|photograph|painting|saga|soundtrack|artwork|drawing|film|sculpture|comic book|music video')
MUSIC = {
    'music_item':('sound track|soundtrack|ep|song|album|movement|chant|concerto|melody|record|symphony|track|tune|'
                  'ballad|opera|audiobook|instrumental|single|remix|anthem|composition|serenade|piece|suite|sonata'),
    'service':('spotify|zvooq|deezer|amazon prime music|amazon music|last fm|lastfm|last.fm|youtube|google music|'
               'google play music|vimeo|groove shark|grooveshark|pandora|itunes|netflix|slacker|iheart|'
               'iheartradio|iheart radio|soundcloud|apple music|tidal|google play|napster|tunein|sirius xm'),
    'sort':('top fifty|top twenty|top ten|top 50|top 20|top 10|top-50|top-20|top-10|top|good|'
            'most popular|popular|best|greatest|last|latest|newest|new|recent|oldest|favorite|new release'),
    'year':'twenties|thirties|fourties|forties|fifties|sixties|seventies|eighties|nineties|two thousands',
}
GENRE = ('rock|metal|classical|rap|jazz|hip hop|punk|electronic|pop|country|dance|blues|soul|house|reggae|funk|'
         'techno|folklore|disco|rhythm and blues|r&b|salsa|gospel|trance|folk|edm|hip-hop|ska')
