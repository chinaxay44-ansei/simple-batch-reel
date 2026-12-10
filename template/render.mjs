import {bundle} from '@remotion/bundler';
import {selectComposition,renderMedia,renderStill} from '@remotion/renderer';
import {existsSync,mkdirSync,readFileSync,renameSync,unlinkSync} from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=path.dirname(fileURLToPath(import.meta.url));
process.chdir(root);
process.env.TEMP=path.join(root,'.cache','tmp');process.env.TMP=process.env.TEMP;
mkdirSync(process.env.TEMP,{recursive:true});mkdirSync(path.join(root,'out'),{recursive:true});
const p=JSON.parse(readFileSync(path.join(root,'project.json'),'utf8').replace(/^\uFEFF/,''));
const args=process.argv.slice(2);const mode=args[0]??'video';
function option(name,fallback){const i=args.indexOf(name);if(i===-1)return fallback;if(!args[i+1]||args[i+1].startsWith('--'))throw new Error(`Missing ${name} value`);return args[i+1];}
if(!['video','preview','stills'].includes(mode))throw new Error('Use video, preview [--start S --end S], or stills [--times 1,8,30].');
if(typeof p.outputName!=='string'||!p.outputName.trim()||p.outputName.length>120||/[<>:"/\\|?*\u0000-\u001f]/u.test(p.outputName)||/[. ]$/.test(p.outputName)||/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)/i.test(p.outputName))throw new Error('Use a portable filename stem for outputName.');
if(mode==='video'&&p.status!=='ready')throw new Error('Project is draft. Review captions and preview, then set status=ready.');
const browserExecutable=process.env.REEL_BROWSER_EXECUTABLE||undefined;
const serveUrl=await bundle({entryPoint:path.join(root,'src','index.ts'),publicDir:path.join(root,'public')});
const composition=await selectComposition({serveUrl,id:'Reel',browserExecutable});
const lastFrame=composition.durationInFrames-1;
const secFrame=s=>{const n=Number(s);if(!Number.isFinite(n)||n<0||n>p.durationSeconds)throw new Error(`Time out of range: ${s}`);return Math.min(lastFrame,Math.round(n*p.fps));};
const uniqueOutput=(name)=>{let out=path.join(root,'out',name);if(existsSync(out))throw new Error(`Output exists; choose a new --output: ${out}`);return out;};
if(mode==='stills'){
  const times=option('--times',Array.from(new Set([0,Math.min(1.8,p.durationSeconds/2),p.durationSeconds*.3,p.durationSeconds*.7,Math.max(0,p.durationSeconds-.5)])).join(','));
  for(const sec of times.split(',')){
    const frame=secFrame(sec);const output=uniqueOutput(`review-${frame}.jpg`);
    await renderStill({serveUrl,composition,browserExecutable,output,frame,imageFormat:'jpeg',jpegQuality:90});console.log(`Saved ${output}`);
  }
}else{
  const preview=mode==='preview';let frameRange;
  if(preview){
    const start=secFrame(option('--start','0'));
    const endSeconds=Number(option('--end',String(Math.min(5,p.durationSeconds))));
    if(!Number.isFinite(endSeconds)||endSeconds<0||endSeconds>p.durationSeconds)throw new Error('Preview end is out of range');
    const endExclusive=Math.min(composition.durationInFrames,Math.round(endSeconds*p.fps));
    if(start>=endExclusive)throw new Error('Preview end must follow start');
    frameRange=[start,endExclusive-1];
  }
  const name=option('--output',`${p.outputName}${preview?'-preview':''}.mp4`);
  if(path.basename(name)!==name||!name.endsWith('.mp4'))throw new Error('--output must be a plain .mp4 filename, inside out/');
  const output=uniqueOutput(name);const cover=preview?null:output.replace(/\.mp4$/,'-cover.jpg');
  if(cover&&existsSync(cover))throw new Error(`Cover exists; choose a new --output: ${cover}`);
  const partial=output.replace(/\.mp4$/,'.partial.mp4');
  if(existsSync(partial))throw new Error(`Partial render exists: ${partial}; inspect or remove it before retrying.`);
  let previous=-1;
  try{
    await renderMedia({serveUrl,composition,browserExecutable,outputLocation:partial,codec:'h264',audioCodec:'aac',crf:preview?25:18,x264Preset:'fast',concurrency:4,scale:preview?0.5:1,frameRange,onProgress:p=>{const n=Math.floor(p.progress*10)*10;if(n!==previous){console.log(`Render ${n}%`);previous=n;}}});
    renameSync(partial,output);console.log(`Saved ${output}`);
    if(cover){
      const coverComposition=await selectComposition({serveUrl,id:'Cover',browserExecutable});
      const coverTime=p.cover?.timeSeconds??p.durationSeconds/2;
      const coverFrame=Math.min(coverComposition.durationInFrames-1,Math.max(0,Math.round(coverTime*p.fps)));
      const coverPartial=cover.replace(/\.jpg$/,'.partial.jpg');
      if(existsSync(coverPartial))throw new Error(`Partial cover exists; inspect or remove it before retrying: ${coverPartial}`);
      try{
        await renderStill({serveUrl,composition:coverComposition,browserExecutable,output:coverPartial,frame:coverFrame,imageFormat:'jpeg',jpegQuality:94});
        renameSync(coverPartial,cover);console.log(`Saved ${cover}`);
      }catch(e){if(existsSync(coverPartial))unlinkSync(coverPartial);throw e;}
    }
  }catch(e){if(existsSync(partial))unlinkSync(partial);throw e;}
}
