// node render.js <job.json> <out.mp4> [--stills t1,t2,...]   (polices : FONT_DIR = dossier files de @fontsource/bricolage-grotesque)
const fs=require('fs'),path=require('path'),{spawn,execFileSync}=require('child_process'),{chromium}=require('playwright');
(async()=>{const [job,out,flag,ts]=process.argv.slice(2),J=JSON.parse(fs.readFileSync(job));
const F=w=>'data:font/woff2;base64,'+fs.readFileSync(path.join(process.env.FONT_DIR,`bricolage-grotesque-latin-${w}-normal.woff2`)).toString('base64');
const b=await chromium.launch(),p=await b.newPage({viewport:{width:1080,height:1920}});p.on('pageerror',e=>{console.error(e);process.exit(1)});
await p.setContent(fs.readFileSync(path.join(__dirname,'scene.html'),'utf8').replace('FONT8',F(800)).replace('FONT6',F(600)));
await p.evaluate(()=>Promise.all([document.fonts.load('800 40px BG'),document.fonts.load('600 40px BG')]));
const T=await p.evaluate(j=>setup(j),J);const grab=f=>p.evaluate(f=>{draw(f);return document.getElementById('c').toDataURL('image/jpeg',.94).slice(23)},f).then(s=>Buffer.from(s,'base64'));
if(flag==='--stills'){for(const t of ts.split(','))fs.writeFileSync(`${out}-${t}.jpg`,await grab(Math.round(t*30)));console.log(JSON.stringify(T));await b.close();return}
const wav=out+'.wav',tj=out+'.json';fs.writeFileSync(tj,JSON.stringify(T));execFileSync('python3',[path.join(__dirname,'audio.py'),tj,wav]);
const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-c:v','mjpeg','-r','30','-i','-','-i',wav,'-vf','scale=in_range=full:out_range=tv,format=yuv420p','-c:v','libx264','-crf','18','-preset','fast','-threads','2','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',out],{stdio:['pipe','inherit','inherit']});
for(let f=0;f<T.dur*30;f++){if(!ff.stdin.write(await grab(f)))await new Promise(r=>ff.stdin.once('drain',r))}
ff.stdin.end();await new Promise(r=>ff.on('close',r));fs.unlinkSync(wav);fs.unlinkSync(tj);await b.close();console.log('OK',out,JSON.stringify(T))})();
