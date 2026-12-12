const pptxgen = require("pptxgenjs");
const d = require("./results.json");
const p = new pptxgen(); p.layout = "LAYOUT_16x9"; p.title = "Mini-Tor";
const BG="0F1420", INK="E8EDF6", ACC="5EEAD4", MUT="8B97AD", WARN="FB7185", CARD="18202F";
function slide(title, notes){ const s=p.addSlide(); s.background={color:BG};
  s.addText(title,{x:0.5,y:0.3,w:9,h:0.7,fontSize:28,bold:true,color:ACC,fontFace:"Calibri",isTextBox:true,margin:0});
  if(notes) s.addNotes(notes); return s; }
function bullets(s, items, y=1.3){ s.addText(items.map((t,i)=>({text:t,options:{bullet:true,breakLine:i<items.length-1,paraSpaceAfter:8}})),
  {x:0.5,y,w:9,h:3.8,fontSize:18,color:INK,fontFace:"Calibri",valign:"top",isTextBox:true}); }
let s=p.addSlide(); s.background={color:BG};
s.addText("Mini-Tor",{x:0.5,y:1.6,w:9,h:1,fontSize:54,bold:true,color:ACC,isTextBox:true});
s.addText("Onion routing chat: hide who talks to whom",{x:0.5,y:2.7,w:9,h:0.6,fontSize:22,color:INK,isTextBox:true});
s.addText("Cryptography term project, Topic 11",{x:0.5,y:3.4,w:9,h:0.5,fontSize:16,color:MUT,isTextBox:true});
s.addNotes("Say: encryption hides content, not metadata. Onion routing hides the path.");
s=slide("The problem","Ask the audience: who can see who you talk to even over HTTPS?");
bullets(s,["Encryption hides WHAT you send, not WHO talks to WHOM","Observers still see source, destination and timing","Goal: no single party links sender and receiver"]);
s=slide("The onion idea","Walk through the 3 locks. Entry knows the client, Exit knows Bob, nobody knows both.");
const nodes=["Client","Entry","Middle","Exit","Bob"];
nodes.forEach((n,i)=>{ s.addShape(p.ShapeType.roundRect,{x:0.4+i*1.9,y:1.9,w:1.5,h:0.9,fill:{color:CARD},line:{color:ACC,width:1},rectRadius:0.1});
  s.addText(n,{x:0.4+i*1.9,y:1.9,w:1.5,h:0.9,align:"center",valign:"middle",fontSize:18,color:INK,isTextBox:true});
  if(i<4) s.addText("→",{x:1.9+i*1.9,y:1.95,w:0.4,h:0.8,fontSize:26,color:ACC,align:"center",isTextBox:true,margin:0}); });
bullets(s,["Wrap the message in 3 encryption layers, one per node","Each node peels exactly one layer and sees only previous and next hop"],3.3);
s=slide("Cryptographic design","Why not raw RSA? It cannot wrap a growing packet. Hybrid: X25519 + HKDF + AES-GCM.");
bullets(s,["Per hop: ephemeral X25519 key exchange, HKDF-SHA256, AES-256-GCM","Fresh keys per message: forward secrecy; GCM tag: tamper detection","Python cryptography library, no custom primitives","Replies wrapped hop by hop; the client strips 3 layers","Directory publishes node keys; revoke = remove from directory"]);
s=slide("Threat model","Be honest about limits: this is what makes viva questions easy.");
bullets(s,["Assumed: passive observer, 1 of 3 nodes compromised, curious receiver","Guaranteed: no node links sender to receiver; integrity; replay rejected","Out of scope: global timing adversary, all nodes colluding, exit sees plaintext (same as Tor)"]);
s=slide("Live demo","Switch to the deployed app. Send a message, show peeling, open the guided tour.");
bullets(s,["Packet journey: each node card shows exactly what it sees","Mailbox chat between two visitors; revoke Middle for yourself only","Guided tour built into the UI"]);
s=slide("Chat and abuse protection","Show two browser windows: register alice in one, message her from the other. Then explain revoke is per visitor.");
bullets(s,["Anonymous mailboxes: the exit relay delivers text to a handle, never the sender","Secret token: 128-bit, server keeps only its SHA-256","Revoke a relay for yourself only (signed cookie); operator revoke needs a secret token","Rate limits, bounded memory, CSP headers: safe on a free public host"]);
s=slide("Attack 1: size correlation","Show Adversary mode, Size correlation button.");
s.addChart(p.charts.BAR,[{name:"No padding",labels:["Entry","Middle","Exit"],values:d.size.no_padding},{name:"Fixed cells",labels:["Entry","Middle","Exit"],values:d.size.with_padding}],
 {x:0.5,y:1.2,w:9,h:3.9,barDir:"col",chartColors:[WARN,ACC],showLegend:true,legendColor:INK,legendPos:"b",showValue:true,dataLabelColor:INK,catAxisLabelColor:INK,valAxisLabelColor:MUT,valGridLine:{color:"2C3850",size:0.5},showTitle:true,title:"Packet size seen per hop (bytes)",titleColor:INK});
s=slide("Attack 2: timing correlation","Explain: simulated clock model. Delay trades latency for anonymity.");
s.addChart(p.charts.BAR,[{name:"Attacker accuracy %",labels:d.timing.map(r=>r.max_delay_per_hop_ms+" ms"),values:d.timing.map(r=>r.attacker_accuracy_pct)}],
 {x:0.5,y:1.2,w:9,h:3.9,barDir:"col",chartColors:[WARN],showLegend:false,showValue:true,dataLabelColor:INK,catAxisLabelColor:INK,valAxisLabelColor:MUT,valGridLine:{color:"2C3850",size:0.5},showTitle:true,title:"Attacker accuracy vs max random delay per hop",titleColor:INK});
s=slide("Tamper, replay, compromised node","Run each button live.");
bullets(s,["Tamper: one flipped bit, GCM tag fails, packet dropped","Replay: delivered twice without protection, dropped with seen-set","Compromised Middle node: sees only Entry and Exit"]);
s=slide("Security vs usability","Padding about 2.7x bandwidth at 3 hops; 20 ms delay per hop raises latency from ~0.2 ms to ~19 ms.");
const b=d.bench.filter(r=>r.max_delay_ms==0);
s.addTable([["Hops","Padding","Median ms","Wire bytes"].map(t=>({text:t,options:{bold:true,color:"04201C",fill:{color:ACC}}}))].concat(
 b.map(r=>[r.hops,r.padding?"yes":"no",r.median_ms,r.wire_bytes].map(v=>({text:String(v),options:{color:INK,fill:{color:CARD}}})))),
 {x:0.8,y:1.3,w:8.4,fontSize:14,border:{type:"solid",color:"2C3850",pt:0.5}});
s=slide("Limits and future work","Finish on honest limits and one question for the next group.");
bullets(s,["Wrapper runs server-side in this demo; per-message paths, no cover traffic","Nodes share one process on free hosting","Next: wrapper in the browser (Web Crypto), separate relay services, telescoping circuits"]);
p.writeFile({fileName:"Mini-Tor_Slides.pptx"}).then(()=>console.log("ok"));
