import type {CameraSpec,MusicSpec} from './fx/reelfx';
export type Word={text:string;start:number;end:number};
export type Caption={text:string;start:number;end:number;words?:Word[]};
export type Phase={at:number;eyebrow?:string;text:string;suffix?:string};
export type Insert={start:number;end:number;kind:'image'|'video'|'sticker'|'tiles'|'card'|'document';src?:string;motion?:'kenburns'|'static';trim?:number;fit?:'cover'|'contain';x?:number;y?:number;width?:number;height?:number;tiles?:{text:string;color?:string}[];eyebrow?:string;text?:string;suffix?:string;phases?:Phase[]};
export type Tokens={
  background:string;text:string;titleTop:number;titleSize:number;sublineSize:number;titleTracking:number;
  captionTop:number;captionSize:number;captionMaxWidth:number;captionPadX:number;captionPadY:number;captionBg:string;captionText:string;captionAccent:string;
  listTop:number;listLeft:number;listSize:number;numberSize:number;listGap:number;
  imageX:number;imageY:number;imageWidth:number;imageHeight:number;stickerX:number;stickerY:number;stickerWidth:number;stickerHeight:number;cardBg:string;cardText:string;
  titleDuration?:number;titleDelay?:number;captionStroke?:number;
  bannerHeight?:number;bannerPadX?:number;bannerPadY?:number;bannerRadius?:number;bannerBg?:string;
  speakerOffsetY?:number;editorialSublineTop?:number;
  sublineTop?:number;sublinePadX?:number;sublinePadY?:number;sublineRadius?:number;sublineBg?:string;sublineText?:string;captionShadow?:string;
};
export type Project={
  schemaVersion:1;status:'draft'|'ready';style:{id:string;renderer:string;tokens:Tokens};
  durationSeconds:number;fps:number;language:string;direction:'ltr'|'rtl';outputName:string;
  cover?:{timeSeconds:number;title:string};
  title:string;subline?:string;speaker:{src:string;scale:number;x:number;y:number;camera?:CameraSpec};music?:MusicSpec;font:{regular:string;bold:string;italic?:string};
  editorial?:{headSrc:string;sections:{at:number;title:string;subline?:string;dark?:boolean}[];outro?:{at:number;eyebrow?:string;title:string;subline?:string}};
  captions:Caption[];keywords:string[];list:{at:number;text:string}[];headlineChanges:{at:number;title:string;subline?:string}[];
  inserts:Insert[];emojis:{src:string;start:number;end:number;x:number;y:number;size?:number}[];sounds:{src:string;start:number;volume?:number}[];
};
export function localPath(s:string):string{
  if(typeof s!=='string'||!s||s.startsWith('/')||s.includes('\\')||s.split('/').some(s=>s==='..'||s==='.')||/^[a-z]+:/i.test(s))throw new Error(`Expected public-relative local file: ${s}`);
  return s;
}
export function mediaPaths(p:Project):string[]{return [p.speaker.src,p.font.regular,p.font.bold,...(p.font.italic?[p.font.italic]:[]),...(p.editorial?.headSrc?[p.editorial.headSrc]:[]),...p.inserts.flatMap(i=>i.src?[i.src]:[]),...p.emojis.map(i=>i.src),...p.sounds.map(i=>i.src),...(p.music?[p.music.src]:[])].map(localPath);}
export function validateProject(p:Project):void{
  if(p.schemaVersion!==1||!Number.isFinite(p.durationSeconds)||p.durationSeconds<=0||!Number.isInteger(p.fps)||p.fps<1)throw new Error('Invalid project version, duration or fps');
  if(!['draft','ready'].includes(p.status)||!['ltr','rtl'].includes(p.direction))throw new Error('Invalid status/direction');
  if(p.cover&&(!Number.isFinite(p.cover.timeSeconds)||p.cover.timeSeconds<0||p.cover.timeSeconds>p.durationSeconds||!p.cover.title.trim()))throw new Error('Invalid cover time or title');
  if(p.style.renderer==='editorial-split'){
    if(!p.editorial?.headSrc||!p.editorial.sections?.length||p.editorial.sections[0].at!==0)throw new Error('editorial-split needs headSrc and sections beginning at 0');
    let previous=-1;
    for(const section of p.editorial.sections){if(!Number.isFinite(section.at)||section.at<=previous||section.at>=p.durationSeconds||!section.title?.trim())throw new Error('Invalid editorial sections');previous=section.at;}
    if(p.editorial.outro&&(!Number.isFinite(p.editorial.outro.at)||p.editorial.outro.at<0||p.editorial.outro.at>=p.durationSeconds||!p.editorial.outro.title?.trim()))throw new Error('Invalid editorial outro');
  }
  const timing=(s:number,e:number)=>{if(!Number.isFinite(s)||!Number.isFinite(e)||s<0||s>=e||e>p.durationSeconds+.001)throw new Error(`Invalid time range ${s}–${e}`);};
  let end=0;
  for(const c of p.captions){timing(c.start,c.end);if(c.start<end-.001||!c.text.trim())throw new Error('Empty/overlapping caption');end=c.end;}
  for(const i of p.inserts){timing(i.start,i.end);if(!['image','video','sticker','tiles','card','document'].includes(i.kind))throw new Error(`Unsupported insert: ${i.kind}`);}
  for(const e of p.emojis)timing(e.start,e.end);
  mediaPaths(p);
}
