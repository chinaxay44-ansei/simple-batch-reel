import React from 'react';
import {AbsoluteFill,Audio,Img,OffthreadVideo,Sequence,staticFile,useCurrentFrame,useVideoConfig} from 'remotion';
import {Gif} from '@remotion/gif';
import type {Insert,Project} from './types';
import {MusicBed,Speaker} from './fx/layers';
import {kenBurns} from './fx/reelfx';

const ease=(v:number)=>1-Math.pow(1-Math.max(0,Math.min(1,v)),3);
const asset=(s:string)=>staticFile(s);
const clean=(s:string)=>s.toLocaleLowerCase().replace(/^[.,!?;:，。！？；：“”"'()]+|[.,!?;:，。！？；：“”"'()]+$/gu,'');
const CaptionLayer:React.FC<{p:Project}>=({p})=>{
  const {fps}=useVideoConfig();const sec=useCurrentFrame()/fps;const t=p.style.tokens;
  const c=p.captions.find(c=>sec>=c.start&&sec<c.end);if(!c)return null;
  const keys=new Set(p.keywords.map(clean));
  const phrases=[...keys].filter(Boolean).sort((a,b)=>b.length-a.length).map(s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
  const withoutWords=phrases.length?c.text.split(new RegExp(`(${phrases.join('|')})`,'giu')).map((part,i)=><span key={i} style={{color:keys.has(clean(part))?t.captionAccent:t.captionText}}>{part}</span>):c.text;
  return <div style={{position:'absolute',top:t.captionTop,left:0,right:0,display:'flex',justifyContent:'center',zIndex:30}}>
    <div dir={p.direction} lang={p.language} style={{maxWidth:t.captionMaxWidth,background:t.captionBg,padding:`${t.captionPadY}px ${t.captionPadX}px`,fontSize:t.captionSize,lineHeight:1.13,fontWeight:400,textAlign:'center',color:t.captionText,whiteSpace:'pre-wrap',overflowWrap:'break-word'}}>
      {c.words?.length?c.words.map((w,i)=><React.Fragment key={i}><span style={{color:keys.has(clean(w.text))?t.captionAccent:t.captionText}}>{w.text}</span>{i<c.words!.length-1?' ':''}</React.Fragment>):withoutWords}
    </div>
  </div>;
};
export const InsertLayer:React.FC<{p:Project;item:Insert}>=({p,item})=>{
  const f=useCurrentFrame();const {fps}=useVideoConfig();const t=p.style.tokens;const sec=f/fps+item.start;
  const v=ease(f/(fps*.22));const sticker=item.kind==='sticker';
  const width=item.width??(sticker?t.stickerWidth:t.imageWidth);const height=item.height??(sticker?t.stickerHeight:t.imageHeight);
  const phase=item.phases?.filter(x=>sec>=x.at).at(-1)??item;
  return <div style={{position:'absolute',left:item.x??(sticker?t.stickerX:t.imageX),top:item.y??(sticker?t.stickerY:t.imageY),width,height,opacity:v,transform:`translateY(${(1-v)*20}px) scale(${.97+.03*v})`,transformOrigin:'center top',zIndex:20}}>
    {item.kind==='image'&&<div style={{width:'100%',height:'100%',overflow:'hidden',boxShadow:'0 4px 15px #0006'}}><Img src={asset(item.src!)} style={{width:'100%',height:'100%',objectFit:item.fit??'cover',transform:item.motion==='static'?undefined:kenBurns(f,fps,item.src!,{zoom:.06})}}/></div>}
    {item.kind==='video'&&<OffthreadVideo src={asset(item.src!)} muted trimBefore={Math.round((item.trim??0)*fps)} style={{width:'100%',height:'100%',objectFit:item.fit??'cover',boxShadow:'0 4px 15px #0006'}}/>}
    {sticker&&<Img src={asset(item.src!)} style={{width:'100%',height:'100%',objectFit:'contain',filter:'drop-shadow(0 7px 10px #0005)'}}/>}
    {item.kind==='tiles'&&<div style={{height:'100%',display:'flex',gap:14,alignItems:'center',justifyContent:'center'}}>
      {(item.tiles??[]).map((s,i)=><div key={i} style={{flex:1,minWidth:0,height:170,background:s.color??t.cardBg,display:'flex',alignItems:'center',justifyContent:'center',padding:12,fontSize:34,fontWeight:700,color:t.cardText,textAlign:'center',transform:`translateY(${Math.sin(f/10+i)*4}px)`,boxShadow:'0 5px 15px #0004'}}>{s.text}</div>)}
    </div>}
    {item.kind==='card'&&<div dir={p.direction} style={{height:'100%',background:t.cardBg,color:t.cardText,display:'flex',flexDirection:'column',alignItems:'center',justifyContent:'center',padding:22,boxShadow:'0 4px 16px #0005',textAlign:'center'}}>
      {phase.eyebrow&&<div style={{fontSize:38}}>{phase.eyebrow}</div>}
      <div style={{fontWeight:700,fontSize:phase.suffix?118:80,letterSpacing:phase.suffix?-5:-1,lineHeight:1.1,overflowWrap:'anywhere'}}>{phase.text}<span style={{fontSize:83}}>{phase.suffix}</span></div>
    </div>}
    {item.kind==='document'&&<div dir={p.direction} style={{height:'100%',background:t.cardBg,color:t.cardText,display:'flex',alignItems:'center',justifyContent:'center',gap:30,padding:22,boxShadow:'0 4px 16px #0005'}}>
      <div style={{flexShrink:0,width:115,height:151,border:`4px solid ${t.cardText}`,paddingTop:28,textAlign:'center',fontSize:41,fontWeight:700,transform:'rotate(-5deg)'}}>PDF<div style={{margin:'17px 17px 0',height:4,background:'#999'}}/><div style={{margin:'10px 17px',height:4,background:'#999'}}/></div>
      <div>{phase.eyebrow&&<div style={{fontSize:38}}>{phase.eyebrow}</div>}<div style={{fontSize:85,fontWeight:700,lineHeight:1.1}}>{phase.text}</div></div>
    </div>}
  </div>;
};
export const EmojiLayer:React.FC<{e:Project['emojis'][number]}>=({e})=>{
  const f=useCurrentFrame();const {fps}=useVideoConfig();const v=ease(f/(fps*.28));const size=e.size??116;
  const style:React.CSSProperties={position:'absolute',left:e.x,top:e.y+Math.sin(f/15)*4,transform:`scale(${v})`,zIndex:22,filter:'drop-shadow(0 4px 6px #0004)',objectFit:'contain'};
  return /\.gif$/i.test(e.src)
    ? <Gif src={asset(e.src)} width={size} height={size} fit='contain' style={style}/>
    : <Img src={asset(e.src)} width={size} height={size} style={style}/>;
};
export const CleanList:React.FC<{p:Project}>=({p})=>{
  const {fps}=useVideoConfig();const sec=useCurrentFrame()/fps;const t=p.style.tokens;
  const heading=p.headlineChanges.filter(x=>sec>=x.at).at(-1)??p;
  return <AbsoluteFill lang={p.language} style={{background:t.background,fontFamily:'SimpleReel,sans-serif',overflow:'hidden'}}>
    <Speaker p={p}/>
    <div dir={p.direction} style={{position:'absolute',left:32,right:32,top:t.titleTop,textAlign:'center',color:t.text,textShadow:'0 3px 5px #0007',zIndex:25}}>
      <div style={{fontSize:t.titleSize,fontWeight:700,letterSpacing:t.titleTracking,lineHeight:1.04}}>{heading.title}</div>
      {heading.subline&&<div style={{fontSize:t.sublineSize,marginTop:8,lineHeight:1.1}}>{heading.subline}</div>}
    </div>
    <div style={{position:'absolute',top:t.listTop,left:t.listLeft,color:t.text,fontWeight:700,textShadow:'0 2px 5px #0009',zIndex:15}}>
      {p.list.map((item,i)=>{const v=ease((sec-item.at)/.20);return <div key={i} style={{height:t.listGap,display:'flex',gap:9,alignItems:'center',whiteSpace:'nowrap'}}>
        <span style={{fontSize:t.numberSize,width:58}}>{i+1}.</span><span style={{fontSize:t.listSize,letterSpacing:-.6,opacity:v,transform:`translateX(${(1-v)*-9}px)`}}>{item.text}</span>
      </div>})}
    </div>
    {p.inserts.map((item,i)=><Sequence key={i} from={Math.round(item.start*fps)} durationInFrames={Math.max(1,Math.round(item.end*fps)-Math.round(item.start*fps))}><InsertLayer p={p} item={item}/></Sequence>)}
    {p.emojis.map((e,i)=><Sequence key={i} from={Math.round(e.start*fps)} durationInFrames={Math.max(1,Math.round(e.end*fps)-Math.round(e.start*fps))}><EmojiLayer e={e}/></Sequence>)}
    <CaptionLayer p={p}/>
    {p.sounds.map((s,i)=><Sequence key={i} from={Math.round(s.start*fps)}><Audio src={asset(s.src)} volume={s.volume??.14}/></Sequence>)}
    <MusicBed p={p}/>
  </AbsoluteFill>;
};
