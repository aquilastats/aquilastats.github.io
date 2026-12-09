/* One place for data source settings.
   API_BASE = "" -> the site only reads the baked snapshot (data/data.js).
   API_BASE = "https://your-worker.example.workers.dev" -> the site also polls the FPL API through
   the proxy in /proxy while a match is in progress, and falls back to the snapshot if the proxy fails. */
window.AQ_CONFIG={
 // Typical Premier League places. The API has no qualification data, so these are labelled as typical, not confirmed.
 ZONES:[{from:1,to:4,cls:"z-cl",label:"Champions League places (typical)"},{from:5,to:5,cls:"z-el",label:"Europa League place (typical)"},{from:18,to:20,cls:"z-rel",label:"Relegation places"}],
 API_BASE:"https://aquila-fpl-proxy.aquilastats.workers.dev",
 POLL_MS:60000,        // the FPL API itself refreshes about once a minute, so polling faster adds nothing
 MAX_BACKOFF_MS:300000,// after errors the delay doubles up to 5 minutes
 LEAD_MS:10*60000,     // start polling this long before kickoff
 TAIL_MS:170*60000     // keep polling this long after kickoff if the match is not marked finished
};
