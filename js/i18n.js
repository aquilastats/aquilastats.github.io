/* Text lookup. English now; Arabic is added in the language pass. */
(function(){
const EN={
 "unk.team":"Unknown team","unk.player":"Unknown player",
 "nav.matches":"Matches","nav.table":"Table","nav.quiz":"Quiz","nav.fantasy":"Fantasy","nav.data":"Data",
 "d.yesterday":"Yesterday","d.today":"Today","d.tomorrow":"Tomorrow","d.pick":"Pick a date",
 "f.all":"All","f.live":"Live","f.fav":"Favourites",
 "st.ns":"Not started","st.live":"Live","st.ft":"Full time","st.pp":"Postponed","st.wait":"Result pending","st.ko":"Kicked off",
 "st.waitn":"Kickoff time passed. The data snapshot is older than the match, so the score is not here yet.",
 "fresh.live":"Live data fetched at {t} (updates about once a minute)","fresh.snap":"Data snapshot from {d} ({ago}).","fresh.off":"Live updates are off.","fresh.live2":"Live data fetched at {t}.","fresh.err":"Live fetch failed ({e}); showing the snapshot.",
 "gw":"Gameweek {n}","pl":"Premier League",
 "upd":"Data updated {ago}","upd.now":"just now","upd.min":"{n} min ago","upd.h":"{n} h ago","upd.d":"{n} d ago",
 "upd.note":"Live scores come from a snapshot of the free Fantasy Premier League data, not a live feed.",
 "empty.day":"No Premier League matches on this date.","empty.live":"No live matches in the latest snapshot.","empty.fav":"No matches for your favourites on this date. Follow a team with the star.",
 "next.day":"Next match day: {d}","prev.day":"Previous match day: {d}",
 "fav.follow":"Follow","fav.following":"Following","table":"Table","scorers":"Top scorers","min":"min","tbc":"TBC"
};
EN["offline.title"]="You are offline";EN["offline.body"]="This page is not saved on your device yet. Pages you opened before still work, with the last saved data.";EN["offline.banner"]="You are offline. Showing the last saved data.";Object.assign(EN,{"ab.title": "About the data", "ab1": "<b>Sources.</b> Tables, fixtures, results, squads and scorers for every competition come from ESPN's public soccer feed. Premier League match detail (goals, assists, cards, saves, bonus, expected goals and assists) comes from the free Fantasy Premier League API. The Egyptian Premier League has no free fixture feed, so its table and scorers come from the English Wikipedia article and its results and lineups from FIFA's public match sheets.", "ab2": "<b>Coverage.</b> 77 competitions in 41 countries and regions, 10 of them women's competitions: tables, fixtures, results, squads, club pages, player pages and top scorers, in English and Arabic.", "ab3": "<b>Snapshot first, live when a match is on.</b> The site ships with a saved snapshot (last one: {u}, through Gameweek {g}). While a Premier League match is in progress it can refresh through a small read-only proxy, at most about once a minute, which is the speed of the source itself. The page shows the time of the last fetch, never a running clock.", "ab4": "<b>Lineups are estimated.</b> Official team sheets are not in the free feeds. A Premier League XI is built from the players who started most in the club's last four finished gameweeks, leaving out players flagged injured or suspended. Egyptian lineups come from the FIFA match sheets. Real lineups will differ.", "ab5": "<b>Not available.</b> Shots, possession, goal minutes, substitutions, venues, referees, ratings, market values, transfer fees, contract ends, height, preferred foot, nationality and shirt numbers. Arabic club names are curated by hand; Arabic player names appear only where a published Arabic name exists.", "ab6": "<b>No scraping.</b> Nothing here is taken from FotMob, SofaScore or WhoScored. News links go to BBC Sport and a Google News search for each club; the site does not copy articles.", "ab7": "Data belongs to its sources, and their terms may restrict public redistribution, so permission should be checked before the site is made public. Aquila Stats is not affiliated with any league, club or governing body.", "ab8": "<b>Arabic names and the encyclopaedia.</b> Arabic club and player names that the feeds do not carry in Arabic are taken from Arabic Wikipedia, which is published under the Creative Commons Attribution-ShareAlike licence (CC BY-SA 4.0). Each article we read is listed in the bake scripts; the licence text is at <a href=\"https://creativecommons.org/licenses/by-sa/4.0/\" target=\"_blank\" rel=\"noopener noreferrer\">creativecommons.org/licenses/by-sa/4.0</a>. Where no Arabic name could be sourced, the Latin name is shown as it is: an honest Latin name is better than a wrong Arabic one.","ab9": "<b>Logos and images.</b> Club crests, competition marks and player photographs belong to their clubs, leagues and photographers and are used here to identify the team or person. Aquila Stats claims no rights over them. If you own one of these images and want it removed, or you spot a wrong score or a wrong name, write to <a href=\"mailto:data@aquilastats.github.io\">data@aquilastats.github.io</a> with the page address and what is wrong, and it will be corrected or removed. See also the <a href=\"privacy.html\">privacy page</a>: the site has no accounts and stores nothing on a server."});EN.footer="Aquila Stats · football data from free public feeds, snapshot taken {d}. Not a live feed. Lineups are estimated where the feed has none. See";EN.footer2="Not affiliated with any league, club or governing body.";
Object.assign(EN,{
"t.home":"Fixtures and results","t.table":"Premier League","t.match":"Match","t.team":"Team","t.player":"Player","t.fav":"Favourites","t.quiz":"Football quiz","t.fantasy":"Fantasy","t.about":"About the data","t.offline":"Offline","brand":"Aquila Stats",
"Mini fantasy":"Mini fantasy","Budget left {v}":"Budget left {v}","Team name":"Team name","Slot":"Slot","Empty":"Empty","Save and get share code":"Save and get share code","Clear":"Clear",
"Friends league":"Friends league","Share code":"Share code","Add":"Add","Save your team, then add friends' codes.":"Save your team, then add friends' codes.",
"All":"All","Season points":"Season points","Last GW points":"Last GW points","Pick all 5 players first.":"Pick all 5 players first.","Share code (send it to friends):":"Share code (send it to friends):","That code is not valid.":"That code is not valid.","My team":"My team","GW{n}":"GW{n}","Season":"Season",
"Football quiz":"Football quiz","Players (1 to 6)":"Players (1 to 6)","+ Add player":"+ Add player","Questions":"Questions","Start":"Start",
"Player {n}":"Player {n}","Question {a} of {b}":"Question {a} of {b}","{name}, your turn":"{name}, your turn","Correct":"Correct","Wrong":"Wrong","Next":"Next","Final scores":"Final scores","Play again":"Play again","Tie: {names}":"Tie: {names}","{name} wins":"{name} wins",
"Match reading":"Match reading","Season comparison":"Season comparison","League position":"League position","Points":"Points","Points are fantasy points from the free public feed, not match ratings.":"Points are fantasy points from the free public feed, not match ratings.","Form points (last 5)":"Form points (last 5)","xG per game":"xG per game","xA per game":"xA per game","Meetings this season":"Meetings this season","No meetings yet this season.":"No meetings yet this season.","Chance quality":"Chance quality","Creation":"Creation","Discipline":"Discipline","Goalkeeping":"Goalkeeping","Match facts":"Match facts","Wins":"Wins","Draws":"Draws",
"xgline":"{h} scored {hg} from {hx} · {a} scored {ag} from {ax}.","Goals against the chances":"Goals against the chances","Last five":"Last five","Points from last five":"Points from last five",
"Season:":"Season:","Last 4 gameweeks:":"Last 4 gameweeks:","Status:":"Status:","available":"available","doubtful or unavailable":"doubtful or unavailable","owned by {n}% of FPL managers":"owned by {n}% of FPL managers","minutes":"minutes",
"news.pl":"Premier League official news","news.bbc":"BBC Sport: Premier League","news.g":"Latest news: {t} (Google News search)"
});
Object.assign(EN,{"nav.home":"Home","nav.leagues":"Leagues","nav.fav":"Favourite","Previous":"Previous","Updated":"Updated","Back":"Back","From the free public feed":"From the free public feed","Expected goals and assists come from the free Fantasy Premier League feed.":"Expected goals and assists come from the free Fantasy Premier League feed.","xG and xA are expected goals and assists from the free Fantasy Premier League feed.":"xG and xA are expected goals and assists from the free Fantasy Premier League feed.","fresh.upd":"Updated {t}","Next":"Next","Filters":"Filters","By time":"By time","countries":"countries","All countries":"All countries","Leagues":"Leagues","Top matches":"Top matches","Your competitions":"Your competitions","Choose your competitions":"Choose your competitions","No matches today in your competitions.":"No matches today in your competitions.","Egyptian Premier League":"Egyptian Premier League","Follow this competition":"Follow this competition","Unfollow":"Unfollow","Edit":"Edit","Competitions":"Competitions","Clubs":"Clubs","Add a competition":"Add a competition","Their matches":"Their matches","None yet.":"None yet.","Nothing followed yet. Add a competition above, or open a club and tap Follow.":"Nothing followed yet. Add a competition above, or open a club and tap Follow.","Competitions, clubs and players you follow":"Competitions, clubs and players you follow","Favourite":"Favourite","All competitions":"All competitions","Today":"Today","Tomorrow":"Tomorrow","Yesterday":"Yesterday","matches today":"matches today","Every competition, one board":"Every competition, one board","No upcoming matches in this window.":"No upcoming matches in this window.","A snapshot from the free public data feeds, refreshed several times a day. Not a live feed.":"A snapshot from the free public data feeds, refreshed several times a day. Not a live feed.","Next matches":"Next matches","Recent results":"Recent results","Full table":"Full table","Results":"Results","Table from the free public data feed. Qualification notes come from the same source; where it gives none, none is shown.":"Table from the free public data feed. Qualification notes come from the same source; where it gives none, none is shown.","This competition has no data yet.":"This competition has no data yet.","Most assists":"Most assists","Player ratings are not in the free data. Expected goals and assists come from the Premier League data feed.":"Player ratings are not in the free data. Expected goals and assists come from the Premier League data feed."});
Object.assign(EN,{"Half time":"Half time"});
const L={en:EN,ar:window.AQ_AR||{}};
function lang(){return (window.AQ_STORE&&AQ_STORE.get("lang","ar"))||"ar"}
window.AQ_LOC=()=>lang()==="ar"?"ar-EG-u-nu-latn":"en-GB";
window.AQ_I18N={dict:L,lang};
window.AQ_T=(k,v)=>{let s=(L[lang()]&&L[lang()][k])||EN[k]||k;if(v)for(const x in v)s=s.replace("{"+x+"}",v[x]);return s};
Object.assign(EN,{"Recent matches":"Recent matches",
"Started":"Started",
"Goals":"Goals",
"Assists":"Assists",
"Opponent":"Opponent",
"Date":"Date",
"Substitutes":"Substitutes",
"Line-ups":"Line-ups",
"Match stats":"Match stats",
"attendance":"attendance",
"own goal":"own goal",
"Last five":"Last five",
"League position":"League position",
"played":"played",
"points":"points",
"Squad":"Squad",
"Goalkeepers":"Goalkeepers",
"Defenders":"Defenders",
"Midfielders":"Midfielders",
"Forwards":"Forwards",
"Goalkeeper":"Goalkeeper",
"Defender":"Defender",
"Midfielder":"Midfielder",
"Forward":"Forward",
"Next matches":"Next matches",
"Recent results":"Recent results",
"Home":"Home",
"Away":"Away",
"Match":"Match",
"About this page":"About this page",
"Other competitions":"Other competitions",
"Wikipedia last updated":"Wikipedia last updated",
"Top scorers":"Top scorers",
"Team":"Team",
"This competition has no data yet.":"This competition has no data yet.",
"No data for this club yet.":"No data for this club yet.",
"No data for this player yet.":"No data for this player yet.",
"No data for this match yet.":"No data for this match yet.",
"No squad list in the free feed for this club.":"No squad list in the free feed for this club.",
"Squad from the free public feed at the last bake. Shirt numbers and ages are the source's, not estimates.":"Squad from the free public feed at the last bake. Shirt numbers and ages are the source's, not estimates.",
"No line-ups in the feed for this match yet. They usually appear about an hour before kickoff.":"No line-ups in the feed for this match yet. They usually appear about an hour before kickoff.",
"No match sheet in this snapshot includes this player. Line-ups are only baked for matches around the last update.":"No match sheet in this snapshot includes this player. Line-ups are only baked for matches around the last update.",
"From the free public feed, snapshotted at the last bake. No rating or market value is invented where the feed has none.":"From the free public feed, snapshotted at the last bake. No rating or market value is invented where the feed has none.",
"Line-ups and stats from the free public feed, snapshotted at the last bake":"Line-ups and stats from the free public feed, snapshotted at the last bake",
"The Egyptian Premier League has no free fixture feed, so this page is a table only: standings and top scorers, copied from the English Wikipedia article and edited by hand at each update. No fixtures ahead and no live scores.":"The Egyptian Premier League has no free fixture feed, so this page is a table only: standings and top scorers, copied from the English Wikipedia article and edited by hand at each update. No fixtures ahead and no live scores.",
"No results yet this season.":"No results yet this season.",
"Snapshot baked from the free public feed":"Snapshot baked from the free public feed",
"Table from the free public data feed. Qualification notes come from the same source; where it gives none, none is shown.":"Table from the free public data feed. Qualification notes come from the same source; where it gives none, none is shown.",});
EN["espn.feed"]="data from the free public ESPN feed";
EN["fpl.feed"]="Premier League data from the free public Fantasy Premier League API";
EN["wiki.feed"]="data from the free public Wikipedia and FIFA feeds";
EN["snapshot.at"]="snapshot taken";
EN["not.live"]="Not a live feed.";
EN["GW"]="GW";
EN["GD.short"]="GD";EN["PL"]="PL";EN["Height, preferred foot, nationality and shirt number are not in the free feed we use, so they are left out rather than guessed."]="Height, preferred foot, nationality and shirt number are not in the free feed we use, so they are left out rather than guessed.";Object.assign(EN,{"Age":"Age","Date of birth":"Date of birth","Shirt number":"Shirt number","In FPL squads":"In FPL squads","Height, preferred foot and nationality are not in the free feed we use, so they are left out rather than guessed.":"Height, preferred foot and nationality are not in the free feed we use, so they are left out rather than guessed.","Player details":"Player details","Lineup":"Lineup","Injuries":"Injuries","Fixtures":"Fixtures"});
})();
