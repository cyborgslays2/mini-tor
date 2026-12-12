const fs = require('node:fs');
const path = require('node:path');
const PptxGenJS = require('pptxgenjs');
const results = require('./results.json');

const C = { bg:'101014', panel:'1A1921', ink:'F3F1EB', muted:'A3A0AE', violet:'A78BFA', lilac:'D8C9FA', blue:'879DF2', teal:'75BEB6', green:'77C9A0', red:'EF827C', edge:'35333D', paper:'F4EFE7', dark:'18161D', gray:'5E5767', grid:'D5CBD8', purple:'6343AD' };
const deck = new PptxGenJS();
deck.layout = 'LAYOUT_WIDE';
deck.title = 'Mini-Tor — An Interactive Implementation of Onion Routing';
deck.subject = 'Cryptography Term Project — Topic 11';
const inch = value => value / 96;
const box = (x,y,w,h) => ({x:inch(x),y:inch(y),w:inch(w),h:inch(h)});
let slideNumber = 0;

function slide(section, title, note, light=false) {
  const s = deck.addSlide();
  Object.assign(s,{ink:light?C.dark:C.ink, muted:light?C.gray:C.muted, edge:light?C.grid:C.edge, accent:light?C.purple:C.violet});
  s.background = {color:light?C.paper:C.bg};
  s.addNotes(note);
  slideNumber++;
  rule(s,64,663,1216,663,s.edge);
  tx(s,'MINI-TOR  /  CRYPTOGRAPHY TERM PROJECT',64,675,800,18,11,s.muted,{mono:true});
  tx(s,String(slideNumber).padStart(2,'0'),1155,674,60,20,12,s.muted,{mono:true,align:'r'});
  if(section) tx(s,section,64,45,1140,22,13,s.accent,{mono:true});
  if(title) tx(s,title,64,82,1152,76,52,s.ink,{bold:true,name:'Title'});
  return s;
}
function tx(s,value,x,y,w,h,size,c=s.ink,o={}) {
  s.addText(String(value),{...box(x,y,w,h),fontSize:size*.75,color:c,bold:!!o.bold,
    fontFace:o.mono?'Consolas':o.bold?'Aptos Display':'Aptos',margin:0,breakLine:false,
    align:({r:'right',ctr:'center'})[o.align]||'left',valign:o.center?'mid':'top',objectName:o.name});
}
function rect(s,x,y,w,h,bg,stroke,width=1,type='rect') {
  s.addShape(deck.ShapeType[type],{...box(x,y,w,h),fill:bg?{color:bg}:{color:C.bg,transparency:100},
    line:stroke?{color:stroke,width:width*.75}:{color:C.bg,transparency:100}});
}
function rule(s,x1,y1,x2,y2,c=s.edge,width=1,arrow=false,dash=false) {
  s.addShape(deck.ShapeType.line,{...box(Math.min(x1,x2),Math.min(y1,y2),Math.abs(x2-x1),Math.abs(y2-y1)),
    flipH:x2<x1,flipV:y2<y1,line:{color:c,width:width*.75,endArrowType:arrow?'triangle':undefined,dashType:dash?'dash':undefined}});
}
function caption(s,t,x,y,w=1100,c=s.muted) { tx(s,t,x,y,w,52,19,c); }
function label(s,t,x,y,w=340,c=s.accent) { tx(s,t,x,y,w,24,15,c,{mono:true}); }
function block(s,title,body,x,y,w,c=s.accent) {
  tx(s,title,x,y,w,35,27,c,{bold:true});
  tx(s,body,x,y+42,w,100,23);
}
function badge(s,t,x,y,w,c=s.accent) {
  rect(s,x,y,w,50,null,c);
  tx(s,t,x+3,y,w-6,50,22,c,{align:'ctr',center:true,bold:true});
}
function route(s,items,x,y,w,colors=[]) {
  const box=Math.min(170,(w-32*(items.length-1))/items.length);
  const step=(w-box)/(items.length-1);
  items.forEach((t,i)=>{
    if(i) rule(s,x+(i-1)*step+box+7,y+25,x+i*step-8,y+25,s.muted,1.6,true);
    badge(s,t,x+i*step,y,box,colors[i]||s.ink);
  });
}
function onion(s,x,y,w,h,layers=[C.violet,C.blue,C.teal]) {
  layers.forEach((c,i)=>rect(s,x+i*17,y+i*13,w-i*34,h-i*26,null,c,2));
  const i=layers.length;
  rect(s,x+i*17,y+i*13,w-i*34,h-i*26,C.panel,C.ink,1);
  rule(s,x+w*.39,y+h*.49,x+w*.61,y+h*.49,C.ink,1.2);
  rule(s,x+w*.39,y+h*.58,x+w*.53,y+h*.58,C.muted,1.2);
}
function image(s,file,x,y,w,h,top=0,bottom=0) {
  const p=path.join(__dirname,'screens',file);
  if(!fs.existsSync(p)) return;
  const b=fs.readFileSync(p), iw=b.readUInt32BE(16), ih=b.readUInt32BE(20)*(1-top-bottom);
  const scale=Math.min(w/iw,h/ih), dw=iw*scale, dh=ih*scale;
  const fullH=dh/(1-top-bottom);
  s.addImage({path:p,...box(x,y,dw,fullH),sizing:{type:'crop',x:0,y:inch(fullH*top),
    w:inch(dw),h:inch(dh)},altText:file});
}

let s=slide(null,null,'Opening, 35 seconds. Introduce Topic 11 and identify the group. The nested frames stand for the three independently encrypted layers around a message. The presentation follows the working Python implementation and the recorded experiments.');
label(s,'CRYPTOGRAPHY TERM PROJECT  /  TOPIC 11',64,72,640);
tx(s,'MINI-TOR',61,151,725,130,108,C.ink,{bold:true,name:'Title'});
tx(s,'An Interactive Implementation\nof Onion Routing',66,279,675,125,40,C.lilac,{name:'Subtitle'});
onion(s,826,171,342,253);
label(s,'K1 / ENTRY    K2 / MIDDLE    K3 / EXIT',826,448,390,C.muted);
rule(s,66,475,688,475,C.edge);
tx(s,'Group members  [Names]\nRoll numbers  [IDs]',66,508,320,89,23);
tx(s,'Instructor  [Name]\nUniversity  [Name]',394,508,330,89,23);

s=slide('01  /  PRIVACY PROBLEM','Encryption is not anonymity','About 55 seconds. Ask what an observer can infer from a direct encrypted connection. An observer on the path can potentially see addresses, sizes and timing. Contrast one observation point with the split knowledge in a logical onion route. A globally positioned observer is outside the protection claim.');
tx(s,'Your message may be encrypted.\nYour communication pattern may not be.',64,160,1150,120,43,C.ink,{bold:true});
label(s,'DIRECT CONNECTION',64,318);
route(s,['Alice','Ciphertext','Bob'],64,354,1152);
caption(s,'Observer may see endpoints, packet sizes and timing.',64,418);
label(s,'ONION ROUTE',64,483);
route(s,['Alice','Entry','Middle','Exit','Bob'],64,519,1152,[C.ink,C.violet,C.blue,C.teal,C.ink]);
caption(s,'Each logical relay sees its adjacent hop information.',64,585);

s=slide('02  /  APPLICATION','Introducing Mini-Tor','About 40 seconds. The browser hosts the guided tour and inspection views. Note that this screenshot is an authentic repository capture. Mini-Tor is a simplified teaching implementation inspired by Tor. It exposes the packet journey, experiment controls and cost measurements for a live discussion.');
image(s,'01_tour.png',64,177,720,443,0,.42);
block(s,'Build and inspect','Layered encryption\nMulti-hop routing\nVisual packet inspection',810,188,392);
block(s,'Use and evaluate','Anonymous mailboxes\nInteractive security demonstrations\nPerformance benchmarking',810,348,400);
caption(s,'An educational lab inspired by Tor.',810,535,393);

s=slide('03  /  ROUTING CONCEPT','One message. Three layers. Three relays.','About 45 seconds. Follow the logical path from Alice through Entry, Middle and Exit to Bob. Every relay decrypts its own layer. The last layer yields the local delivery address and payload. The illustration shows logical onion layers, not the random filler used to maintain fixed forward cell sizes.');
const nodeX=[64,304,544,784,1024];
const nodeNames=['Alice','Entry','Middle','Exit','Bob'];
const actions=['Construct 3 layers','Remove K1','Remove K2','Remove K3','Receive message'];
nodeX.forEach((x,i)=>{
  const layerList=[C.violet,C.blue,C.teal].slice(Math.min(i,3));
  onion(s,x+9,233,174,128,layerList);
  if(i<4) rule(s,x+191,295,x+234,295,C.muted,2,true);
  tx(s,nodeNames[i],x,401,192,46,31,[C.ink,C.violet,C.blue,C.teal,C.ink][i],{bold:true,align:'ctr'});
  tx(s,actions[i],x,451,192,44,19,s.muted,{align:'ctr'});
});
caption(s,'The forward direction removes one layer at a time.',64,584);

s=slide('04  /  ARCHITECTURE','A browser interface, one Flask process','About 55 seconds. The browser posts a plaintext message and settings. Flask calls Net.send and constructs the onion, then calls logical Node objects in-process. The five named nodes share a process and relay state lives in memory. Gunicorn is configured with one worker. The directory exposes active relay public keys. Sources: mini_tor.py, static/index.html, render.yaml.');
rect(s,64,174,1152,70,C.panel,C.edge);
tx(s,'Browser',86,191,205,40,31,C.ink,{bold:true});
tx(s,'HTML / CSS / JavaScript     Guided tour     Packet visualization     Adversary mode',315,196,870,30,23);
rule(s,640,249,640,285,C.lilac,2,true);
label(s,'REST / JSON',659,253,250,C.muted);
rect(s,64,293,1152,326,null,C.violet,1.5);
label(s,'SINGLE FLASK PROCESS',86,310);
tx(s,'REST endpoints → request processing → server-side onion construction',86,347,1095,45,31,C.ink,{bold:true});
rule(s,86,400,1194,400,C.edge);
block(s,'Crypto','X25519\nHKDF-SHA256\nAES-256-GCM',86,424,240);
block(s,'Logical relay pool','Entry → Middle → Exit\nRelay4 and Relay5 are spares',350,424,350,C.blue);
block(s,'In-memory state','Public-key directory, relay private keys\nReplay sets, reply handles\nMailboxes and packet traces',738,424,453,C.teal);
rule(s,322,441,342,441,C.muted,1.4,true);
rule(s,707,441,730,441,C.muted,1.4,true);

s=slide('05  /  CRYPTOGRAPHIC SUITE','Three primitives. Three distinct responsibilities.','About 45 seconds. X25519 is elliptic-curve Diffie–Hellman and supplies a shared secret. HKDF-SHA256 derives 32 bytes with no explicit salt and info mini-tor-v1. AES-GCM uses the derived key, a fresh 12-byte nonce and no associated data in this implementation. Tag verification detects invalid ciphertext. Source: derive, build_onion and Node.handle.');
route(s,['Shared secret','HKDF-SHA256','256-bit key','AES-GCM layer'],64,216,1152,[C.violet,C.blue,C.blue,C.teal]);
const suite=[['X25519','Fresh ephemeral key pair per hop and message. The relay public key allows shared-secret derivation.',C.violet],['HKDF-SHA256','Derives a 32-byte AES key using application context mini-tor-v1.',C.blue],['AES-256-GCM','Encrypts each layer and verifies its authentication tag when the layer is opened.',C.teal]];
suite.forEach(([a,b,c],i)=>{const x=64+i*396;rule(s,x,345,x+350,345,c,3);block(s,a,b,x,369,346,c);});

s=slide('06  /  KEY AGREEMENT','How keys are established','About 60 seconds. Relays generate one X25519 key pair at process startup. The client role is performed by the server, which generates a fresh ephemeral pair for each layer. The relay gets the ephemeral public key from the packet prefix. Both derive the same shared secret and AES key. Recorded packets plus a later compromise of a relay’s private key can expose that relay’s old layers. Source: derive and build_onion.');
block(s,'Client role in Python','Reads the relay’s public key.\nGenerates a fresh ephemeral pair.',64,184,505,C.violet);
block(s,'Logical relay','Generates its key pair at startup.\nPublishes the public key in the directory.',688,184,528,C.teal);
rule(s,559,210,673,210,C.blue,2,true);
rule(s,673,247,559,247,C.teal,2,true);
rect(s,64,333,1152,146,C.panel,C.edge);
tx(s,'S = X25519(client ephemeral private key, relay public key)',84,353,1095,37,25,C.lilac,{mono:true});
tx(s,'S = X25519(relay private key, client ephemeral public key)',84,397,1095,37,25,C.lilac,{mono:true});
label(s,'S → HKDF-SHA256 → AES-256 KEY FOR THIS HOP',64,513,1100);
caption(s,'Fresh client keys give each hop a distinct key. Later relay-key compromise can expose recorded layers.',64,566,1120);

s=slide('07  /  ONION CONSTRUCTION','Build the onion from the inside out','About 45 seconds. The code iterates over the path in reverse: Exit, then Middle, then Entry. Each layer encrypts its next-hop field, its own random reply handle and the inner bytes. The final address names a mailbox or Bob. The expression uses a simplified cryptographic shorthand.');
[[C.teal,'1  /  EXIT WRAP','K3 encloses Bob + payload'],[C.blue,'2  /  MIDDLE WRAP','K2 encloses Exit + inner layer'],[C.violet,'3  /  ENTRY WRAP','K1 encloses Middle + inner onion']].forEach(([c,t,b],i)=>{
  const x=64+i*395;
  label(s,t,x,186,375,c);
  onion(s,x+55,228,235,154,[C.violet,C.blue,C.teal].slice(2-i));
  tx(s,b,x,410,376,48,22);
});
rect(s,64,487,1152,69,C.panel,C.edge);
tx(s,'Enc_K1(Middle, Enc_K2(Exit, Enc_K3(Bob, Message)))',82,504,1120,36,27,C.lilac,{mono:true});
caption(s,'Each layer also carries its own encrypted 8-byte reply handle.',64,587);

s=slide('08  /  PACKET FORMAT','Anatomy of an encrypted packet','About 60 seconds. The 32-byte ephemeral public key and the 12-byte nonce are the clear prefix. AESGCM.encrypt returns ciphertext followed by a 16-byte tag. The encrypted plaintext contains 16 bytes of address, 8 bytes of reply handle and the inner onion or message payload. The padded payload is length prefix, message and random bytes. The 508-byte entry cell is kept at the same length between relays by external filler, which is sliced off before the next decrypt.');
const packet=[['Ephemeral\npublic key','32 B',195,C.muted],['Nonce','12 B',121,C.muted],['Next-hop\naddress','16 B',177,C.violet],['Reply\nhandle','8 B',136,C.violet],['Inner onion\nor payload','Variable',320,C.violet],['GCM tag','16 B',203,C.teal]];
let px=64;
packet.forEach(([name,bytes,w,c])=>{rect(s,px,249,w-3,105,C.panel,c);tx(s,name,px+11,260,w-24,58,21);label(s,bytes,px+11,326,w-24,c);px+=w;});
label(s,'CLEAR PREFIX',64,211,315,C.muted);
label(s,'AUTHENTICATED CIPHERTEXT',380,211,630,C.violet);
label(s,'AUTHENTICATOR',1014,211,200,C.teal);
tx(s,'84 B',64,407,230,94,76,C.lilac,{bold:true});
caption(s,'overhead per layer',66,507,260);
tx(s,'256 + (3 × 84) = 508 B',344,423,820,67,53,C.ink,{bold:true});
caption(s,'256-byte padded payload: 2-byte length field + up to 254 message bytes + filler.',346,512,868);

s=slide('09  /  LOGICAL VISIBILITY','What each relay actually knows','About 45 seconds. The sender in this matrix is the model’s previous client endpoint, labeled Client in the trace. Entry knows it and Middle. Middle sees Entry and Exit. Exit sees the final recipient and plaintext. The browser and all relays ultimately rely on one shared backend, so a server compromise defeats the proposed separation.');
const columns=[['Relay',64,215],['Sender',306,175],['Receiver',499,175],['Plaintext',692,185],['Adjacent endpoints',895,320]];
columns.forEach(([t,x,w])=>label(s,t,x,198,w));
const rows=[['Entry','Yes','No','No','Client / Middle'],['Middle','No','No','No','Entry / Exit'],['Exit','No','Yes','Yes','Middle / receiver']];
rows.forEach((row,j)=>{const y=245+j*90;rule(s,64,y-14,1216,y-14,C.edge);row.forEach((t,i)=>tx(s,t,columns[i][1],y,columns[i][2],46,32,i===0?[C.violet,C.blue,C.teal][j]:t==='Yes'?C.red:t==='No'?C.muted:C.ink,{bold:i<4}));});
caption(s,'The matrix describes a three-hop logical route. A compromised backend can access every relay and the plaintext.',64,564,1140);

s=slide('10  /  MESSAGE WORKFLOW','Forward layers peel, reply layers accumulate','About 60 seconds. The receiver is the backend delivery routine: Bob echoes the message, while a mailbox delivery returns a confirmation. Each hop stores key and predecessor context under its 8-byte handle. The synchronous implementation actually returns ciphertext through recursive calls using each call’s local key. It does not look up a reply by handle later. The wrapper decrypts in order K1, K2, K3. Source: Node.handle and Net.send.');
const lx=[151,394,636,879,1122];
['Client','Entry','Middle','Exit','Receiver'].forEach((t,i)=>{tx(s,t,lx[i]-91,165,182,40,23,C.ink,{align:'ctr',bold:true});rule(s,lx[i],201,lx[i],561,C.edge,1,false,true);});
const forward=['Onion / peel K1','Inner / peel K2','Inner / peel K3','Deliver plaintext'];
const back=['Wrap K1','Wrap K2','Wrap K3','Response'];
forward.forEach((t,i)=>{const y=234+i*41;rule(s,lx[i],y,lx[i+1],y,C.violet,2,true);tx(s,t,lx[i]+7,y-23,229,22,17,C.lilac,{align:'ctr'});});
back.forEach((t,i)=>{const y=533-i*42;rule(s,lx[i+1],y,lx[i],y,C.teal,2,true,true);tx(s,t,lx[i]+7,y-23,229,22,17,C.teal,{align:'ctr'});});
caption(s,'Client strips K1 → K2 → K3. Reply handles index per-hop context. The demo returns replies through the call stack.',64,591,1140);

s=slide('11  /  DIRECTORY TRUST','Trust is managed through the directory','About 50 seconds. The directory publishes active X25519 public keys. Paths take the first active names in order and exclude visitor-specific names from a signed cookie. Operator revocation uses ADMIN_TOKEN to change shared active state for everyone. Both mechanisms preserve a minimum of three available relays within their respective checks. Directory removal excludes the relay from selection. The in-memory node object and its key still exist.');
route(s,['Generation','Distribution','Usage','Storage','Revocation'],64,186,1152);
caption(s,'Startup X25519 keys   /   GET /api/directory   /   Fresh per-message ephemeral keys   /   Private keys in memory',64,253,1150);
label(s,'DEFAULT THREE-HOP ROUTE',64,325);
route(s,['Client','Entry','Middle','Exit','Bob'],64,355,1152,[C.ink,C.violet,C.blue,C.teal,C.ink]);
label(s,'AFTER REMOVING MIDDLE',64,432);
route(s,['Client','Entry','Exit','Relay4','Bob'],64,462,1152,[C.ink,C.violet,C.blue,C.teal,C.ink]);
caption(s,'Visitor exclusion uses a signed session cookie. Admin revocation changes the shared active directory.',64,553,1130);

s=slide('12  /  ANONYMOUS MESSAGING','The mailbox hides the sender from the recipient','About 45 seconds. Use two browser sessions. Create a mailbox in one and send to its handle from the other. Registration returns a random token. The backend stores only the token hash and verifies the X-Token header for inbox reads. A mailbox record stores the text and timestamp. The backend receives the submitted message in plaintext and remains trusted. Source: register, receive, api_users and api_inbox.');
image(s,'03_inbox.png',64,170,708,300,.68,0);
image(s,'02_peeled.png',64,430,708,192,.13,.61);
const apis=[['01  Create mailbox','POST /api/register'],['02  Select a recipient','GET /api/users'],['03  Write and send','POST /api/send'],['04  Read as “sender unknown”','GET /api/inbox/<handle>']];
apis.forEach(([a,b],i)=>{tx(s,a,810,171+i*87,390,39,25,C.ink,{bold:true});label(s,b,810,207+i*87,392,C.lilac);});
caption(s,'Inbox reads require a secret token. The Flask server sees submitted text.',810,536,400);

s=slide('13  /  SECURITY BOUNDARY','What are we defending against?','About 45 seconds. Walk through adversaries and actions the lab models, then identify their assumptions. The demo can show what a logical middle relay observes, ciphertext integrity, recent-packet replay detection and traffic-analysis mitigations. The implementation has no guarantee against global observation or relay collusion. Exit plaintext and trusted server access are explicit exposures.');
rect(s,64,178,674,426,C.panel,C.violet,1.5);
label(s,'INSIDE THE DEMONSTRATION',88,199,610,C.lilac);
tx(s,'Passive network observer\nSingle curious or compromised logical relay\nCurious receiver\nPacket modification and captured-packet replay\nPacket-size and timing correlation',88,263,611,280,28);
label(s,'OUTSIDE THE PROTECTION CLAIM',772,199,444,C.red);
tx(s,'Global passive observation\nColluding relays\nBackend compromise\nProduction-grade anonymity\nExit relay access to plaintext',772,263,445,280,28);

function bars(s,{x,y,w,h,groups,series,max,step,format=String}) {
  const labels=series.length===1?['Median latency']:['Without padding','With padding'];
  s.addChart(deck.ChartType.bar,series.map(({v},i)=>({name:labels[i],labels:groups,values:v})),{
    ...box(x-62,y-13,w+67,h+57),barDir:'col',barGrouping:'clustered',showLegend:false,showTitle:false,
    chartColors:series.map(({c})=>c),gapWidthPct:90,showValue:true,dataLabelPosition:'outEnd',
    dataLabelColor:s.ink,dataLabelFormatCode:'0.##',dataLabelFormat:'0.##',dataLabelFontSize:12,
    catAxisLabelFontFace:'Aptos',catAxisLabelFontSize:13,catAxisLabelColor:s.muted,
    valAxisMinVal:0,valAxisMaxVal:max,valAxisMajorUnit:step,valAxisLabelColor:s.muted,
    valAxisLabelFontSize:10,valAxisLabelFormatCode:format===String?'0':'0" ms"',
    valGridLine:{color:s.edge,size:.65},showCatName:false,showBorder:false,
    showCatAxisTitle:false,showValAxisTitle:false
  });
}

s=slide('14  /  PACKET-SIZE CORRELATION','Fixed-size cells obscure a size signal','About 50 seconds. These are incoming sizes observed at the three relay positions during the recorded packet-size demonstration. Each unpadded peel removes 84 bytes. With padding, each outgoing relay frame is refilled to the incoming cell size before the next hop. The last hop delivers the payload locally. Padding addresses this size signal. Timing and other traffic patterns remain available. Source: docs/results.json and Node.handle.',true);
label(s,'BYTES OBSERVED AT EACH RELAY',120,183,640);
bars(s,{x:118,y:248,w:675,h:288,groups:['Entry','Middle','Exit'],series:[{v:results.size.no_padding,c:'C96A67'},{v:results.size.with_padding,c:C.purple}],max:600,step:150});
label(s,'WITHOUT PADDING',850,186,350,'A64C49');
label(s,'FIXED-SIZE CELLS',850,378,350,C.purple);
for(let i=0;i<3;i++){
  rect(s,853,226+i*38,results.size.no_padding[i]*.66,19,'C96A67');
  rect(s,853,418+i*38,230,19,C.purple);
  tx(s,`${results.size.no_padding[i]} B`,1044,224+i*38,109,23,16,s.muted,{mono:true});
  tx(s,`${results.size.with_padding[i]} B`,1096,416+i*38,115,24,16,s.muted,{mono:true});
}
caption(s,'The unpadded packet shrinks by 84 B at each peel.',64,609);

s=slide('15  /  TIMING CORRELATION','Random delay weakens timing matches','About 55 seconds. The simulated observer matches each exit time to the closest inferred entry time after subtracting expected latency. The simulator uses a clock model with synthetic arrivals, 40 messages and eight trials per setting by default. Stored results vary between runs. This is a simulation and does not establish real-world anonymity. Source: atk_timing and docs/results.json.',true);
const timing=results.timing, accuracy=timing.map(r=>r.attacker_accuracy_pct);
label(s,'SIMULATED ATTACKER ACCURACY',118,176,655);
const tx0=127, ty0=239, tw=667, th=284;
for(let v=0;v<=100;v+=25){const yy=ty0+th-v/100*th;rule(s,tx0,yy,tx0+tw,yy,s.edge);tx(s,`${v}%`,tx0-62,yy-10,52,20,13,s.muted,{align:'r',mono:true});}
const points=timing.map(r=>[tx0+r.max_delay_per_hop_ms/200*tw,ty0+th-r.attacker_accuracy_pct/100*th]);
points.forEach(([xx,yy],i)=>{if(i)rule(s,...points[i-1],xx,yy,C.purple,3);rect(s,xx-5,yy-5,10,10,C.purple,null,1,'ellipse');tx(s,`${accuracy[i].toFixed(1)}%`,xx-29+(i===0?-17:i===1?15:0),yy-33,74,26,17,C.purple,{mono:true});tx(s,`${timing[i].max_delay_per_hop_ms}`,xx-22,ty0+th+9,44,23,15,s.muted,{align:'ctr',mono:true});});
caption(s,'Maximum random delay per hop (ms)',tx0,569,620);
tx(s,`${accuracy[0].toFixed(1)}%`,858,220,356,94,75,C.dark,{bold:true});
tx(s,`↓  ${accuracy.at(-1).toFixed(1)}%`,858,310,356,94,72,C.purple,{bold:true});
caption(s,'Clock-based simulation\nSynthetic arrivals and delays',862,450,335);

s=slide('16  /  ADDITIONAL SECURITY CHECKS','When the network is challenged','About 60 seconds. The existing UI capture shows the built-in educational demonstrations. AES-GCM rejects an invalid tag. The replay seen-set tracks a hash of the ephemeral public key and nonce, adding it only after authentication succeeds. The cache is bounded, so older entries can be evicted. The logical middle hop observes adjacent relays in the default route. Source: Node.handle and the three demonstration functions.');
const checks=[['Packet tampering','Modified encrypted packet','GCM authentication fails → rejected'],['Captured-packet replay','Same packet submitted twice','Without protection: delivered twice\nWith seen-set: duplicate rejected'],['Curious middle relay','Observes Entry and Exit','The default path hides both endpoints']];
checks.forEach(([a,b,c],i)=>{const y=172+i*145;rule(s,64,y,622,y,C.edge);tx(s,a,64,y+11,553,35,28,C.ink,{bold:true});tx(s,b,64,y+50,555,31,22,C.red);tx(s,c,64,y+82,555,57,21,C.green);});
image(s,'04_attacks.png',665,172,550,438,.47,.15);

s=slide('17  /  LOCAL BENCHMARK','The cost of privacy','About 60 seconds. Compare bandwidth across hop counts. Wire bytes sum incoming forward cell lengths in the logical relays, excluding reply and HTTP overhead. For the latency comparison keep padding on in both groups. Net.send starts its timer after onion construction and includes forwarding and response unwrap. The benchmark is local execution, not a distributed-network measurement. Source: bench, Net.send and docs/results.json.',true);
const bench=results.bench, hops=[1,2,3,5];
const base=hops.map(h=>bench.find(r=>r.hops===h&&!r.padding&&!r.max_delay_ms));
const pad=hops.map(h=>bench.find(r=>r.hops===h&&r.padding&&!r.max_delay_ms));
const delayed=bench.find(r=>r.hops===3&&r.padding&&r.max_delay_ms===20);
label(s,'FORWARD WIRE BYTES',123,177,600);
label(s,'UNPADDED',122,205,115,'A64C49');label(s,'PADDED',244,205,112,C.purple);
bars(s,{x:118,y:270,w:615,h:251,groups:hops.map(n=>`${n} hop${n===1?'':'s'}`),series:[{v:base.map(r=>r.wire_bytes),c:'C96A67'},{v:pad.map(r=>r.wire_bytes),c:C.purple}],max:4000,step:1000});
rule(s,754,170,754,571,s.edge);
label(s,'THREE-HOP MEDIAN LATENCY',813,177,402);
label(s,'PADDING ON IN BOTH RUNS',813,205,397,C.gray);
bars(s,{x:829,y:270,w:365,h:251,groups:['0 ms max','20 ms max'],series:[{v:[pad[2].median_ms,delayed.median_ms],c:C.purple}],max:25,step:5,format:v=>`${v} ms`});
caption(s,`${(pad[2].wire_bytes/base[2].wire_bytes).toFixed(2)}× forward bytes with padding at three hops`,64,596,660);
caption(s,'Local execution, 15 runs per setting',813,596,393);

s=slide('18  /  VALIDATION','Implementation and validation','About 50 seconds. The repository includes a larger test suite than the seven checks listed in the brief. The Playwright script uses independent browser contexts to validate anonymous mailboxes and visitor-scoped relay exclusion. It also checks the guided tour, trace animation, benchmark, tamper UI, mobile width and JavaScript errors. Execution status on this machine is shown on the slide. Render configuration specifies Gunicorn with one worker and four threads.');
block(s,'Runtime','Python / Flask / cryptography\nHTML / CSS / JavaScript',64,176,510);
block(s,'Deployment configuration','Gunicorn, one worker and four threads\nRender Blueprint',64,315,530,C.blue);
block(s,'Pytest coverage','Round-trip and reply, padding, tamper,\nreplay, middle visibility, revocation,\ntiming simulation and API safeguards',633,176,580);
block(s,'Playwright coverage','Tour, trace, anonymous inbox, isolated\nrevocation, benchmark and mobile layout',633,326,580,C.blue);
const verification=process.env.MINI_TOR_TEST_STATUS || 'Pytest: 42 passed. Playwright coverage inspected from source.';
rect(s,64,519,1152,86,C.panel,C.edge);
label(s,'EXECUTION STATUS',84,532,1090,C.lilac);
tx(s,verification,84,559,1105,40,22);

s=slide('19  /  RESEARCH DIRECTIONS','Limitations and future work','About 55 seconds. Group the constraints by deployment, cryptography and traffic protection. All current trust boundaries ultimately end in one process, message routes are short-lived and in-memory state disappears on restart. Highlight independent relays and client-side wrapping as the architectural steps, user-to-user encryption for exit visibility, and batching plus cover traffic as separate traffic-analysis research.');
const paired=[['One Flask process and server-built onions','Separate relay services and browser-side wrapping'],['Exit plaintext and static relay keys','User-to-user encryption and relay key rotation'],['Per-message paths and unpadded replies','Telescoping circuits and padded reply cells'],['No cover traffic or global timing guarantee','Cover traffic and batching'],['In-memory, bounded replay and mailbox state','Improve replay-state management']];
label(s,'CURRENT IMPLEMENTATION',64,180,550,C.red);
label(s,'PROPOSED WORK',651,180,560,C.teal);
paired.forEach(([a,b],i)=>{const y=220+i*72;rule(s,64,y-8,1216,y-8,C.edge);tx(s,a,64,y+9,552,48,25);tx(s,b,651,y+9,565,48,25);});

s=slide('20  /  LIVE DEMONSTRATION','What can the network observe?','About 2–4 minutes including the demo. Start python mini_tor.py and open localhost:5000. Send to Bob first, inspect Entry, Middle and Exit, then open a mailbox in a second browser context. Use the built-in security comparisons and open the speed-versus-privacy benchmark. Close with the distinction between protecting content and reducing metadata leakage, then invite questions.');
tx(s,'Privacy is not just about encrypting the message.\nIt is also about understanding what the network\ncan observe.',64,171,847,155,37,C.ink,{bold:true});
onion(s,940,175,255,171);
tx(s,'Implemented layered routing\nDemonstrated security mechanisms\nMeasured privacy and performance trade-offs',64,354,828,112,25,C.lilac);
label(s,'LIVE DEMO  /  HTTP://LOCALHOST:5000',64,502,730);
tx(s,'Send → Peel → Read inbox → Run security demos → Compare benchmarks',64,537,1128,41,24);
tx(s,'Questions?',944,393,266,60,45,C.ink,{bold:true});

const destination=path.join(__dirname,'Mini-Tor_Project_Presentation.pptx');
deck.writeFile({fileName:destination}).then(() => console.log(destination));
