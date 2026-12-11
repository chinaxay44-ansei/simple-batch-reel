import {AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {assignLanes} from './schedule';

export type Row = {id:string; label:string; color:string; textColor?:string};
export type Item = {name:string; rowId:string; at:number; image:string; lane?:0|1};
export type Caption = {start:number; end:number; text:string};
export type Layout = {boardTop:number; boardBottom:number; boardLeft:number; boardWidth:number;
  captionTop:number; captionHeight:number; popTop:number; popScale:number;
  popInSeconds:number; holdSeconds:number; flySeconds:number};
export type VideoConfig = {width:number; height:number; fps:number; durationSeconds:number;
  video:string|null; titleTop:string; titleHighlight:string; rows:Row[]; items:Item[];
  captions:Caption[]; layout:Layout; cover?:{timeSeconds:number; title:string}};
type Props = {configUrl:string; config:VideoConfig|null};
const clamp = {extrapolateLeft:'clamp' as const, extrapolateRight:'clamp' as const};

const Board = ({config}:{config:VideoConfig}) => {
  const {width,height,rows,layout}=config;
  const gap=height*0.0026, boardHeight=height*(layout.boardBottom-layout.boardTop);
  const rowHeight=(boardHeight-gap*(rows.length-1))/rows.length;
  return <div style={{position:'absolute',left:width*layout.boardLeft,top:height*layout.boardTop,width:width*layout.boardWidth}}>
    {rows.map((row)=><div key={row.id} style={{height:rowHeight,display:'flex',gap:width*0.007,marginBottom:gap,boxSizing:'border-box'}}>
      <div style={{width:width*layout.boardWidth*0.12,flexShrink:0,display:'flex',alignItems:'center',justifyContent:'center',
        boxSizing:'border-box',border:`${Math.max(1,width*0.0025)}px solid #e2e7e9`,background:row.color,color:row.textColor || '#fff',
        fontFamily:'Arial, sans-serif',fontWeight:900,fontSize:Math.min(rowHeight*.57,width*.062),textAlign:'center'}}>{row.label}</div>
      <div style={{flex:1,boxSizing:'border-box',border:`${Math.max(1,width*0.0025)}px solid #cbd2d4`,
        backgroundColor:'rgba(19,27,31,.55)',backgroundImage:'linear-gradient(#ffffff0a 1px,transparent 1px),linear-gradient(90deg,#ffffff0a 1px,transparent 1px)',backgroundSize:'30px 30px'}}/>
    </div>)}
  </div>;
};

const Product = ({config,item,itemIndex,lane}:{config:VideoConfig;item:Item;itemIndex:number;lane:number}) => {
  const frame=useCurrentFrame(); const {fps}=useVideoConfig();
  const elapsed=frame/fps-item.at; if(elapsed < 0) return null;
  const {width,height,rows,items,layout}=config;
  const rowIndex=rows.findIndex(row=>row.id===item.rowId);
  if(rowIndex<0) throw new Error(`Unknown rowId for ${item.name}: ${item.rowId}`);
  const col=items.slice(0,itemIndex).filter(other=>other.rowId===item.rowId).length;
  const maxCols=Math.max(1,...rows.map(row=>items.filter(other=>other.rowId===row.id).length));
  const boardWidth=width*layout.boardWidth, labelWidth=boardWidth*.12, gap=height*.0026;
  const rowHeight=(height*(layout.boardBottom-layout.boardTop)-gap*(rows.length-1))/rows.length;
  const bodyLeft=width*layout.boardLeft+labelWidth+width*.007;
  const bodyWidth=boardWidth-labelWidth-width*.007;
  const cardWidth=Math.min(width*.14,(bodyWidth-width*.018)/maxCols-width*.003);
  const cardHeight=Math.min(rowHeight*.86,cardWidth*.75);
  const finalX=bodyLeft+width*.005+col*(cardWidth+width*.004);
  const finalY=height*layout.boardTop+rowIndex*(rowHeight+gap)+(rowHeight-cardHeight)/2;
  const duration=layout.popInSeconds+layout.holdSeconds+layout.flySeconds;
  const move=interpolate(elapsed,[layout.popInSeconds+layout.holdSeconds,duration],[0,1],clamp);
  const scaleLimit=Math.min(layout.popScale,width*.32/cardWidth);
  const scale=interpolate(elapsed,[0,layout.popInSeconds,layout.popInSeconds+layout.holdSeconds,duration],[.65,scaleLimit,scaleLimit,1],clamp);
  // Center isolated items, otherwise use the assigned left/right display lane.
  const otherVisible=items.some((other,index)=>index!==itemIndex && other.at < item.at+duration && other.at+duration > item.at);
  const cx=otherVisible ? width*(lane===0?.33:.67) : width*.5;
  const popX=cx-cardWidth/2;
  const left=interpolate(move,[0,1],[popX,finalX]);
  const top=interpolate(move,[0,1],[height*layout.popTop,finalY]);
  const opacity=interpolate(elapsed,[0,Math.min(.13,layout.popInSeconds)],[0,1],clamp);
  return <div style={{position:'absolute',left,top,width:cardWidth,height:cardHeight,scale:String(scale),opacity,
    transformOrigin:'center center',display:'flex',flexDirection:'column',alignItems:'center',justifyContent:'space-around',
    background:'#fff',boxSizing:'border-box',border:`${Math.max(1,width*.0025)}px solid #e6edf1`,overflow:'hidden',
    boxShadow:'0 2px 5px #0009'}}>
    <Img src={staticFile(item.image)} style={{width:'90%',height:'62%',objectFit:'contain'}}/>
    <div style={{fontFamily:'Arial, sans-serif',fontWeight:900,fontSize:Math.min(cardHeight*.23,cardWidth*.19,cardWidth*1.55/Math.max(1,item.name.length)),lineHeight:1.05,
      color:'#132c41',textAlign:'center',maxWidth:'96%',overflow:'hidden',whiteSpace:'nowrap'}}>{item.name}</div>
  </div>;
};

const Subtitle = ({config}:{config:VideoConfig}) => {
  const frame=useCurrentFrame(); const {fps}=useVideoConfig();
  const t=frame/fps; const cue=config.captions.find(c=>t>=c.start && t<c.end);
  if(!cue) return null;
  const {width,height,layout}=config;
  return <div style={{position:'absolute',left:width*(layout.boardLeft+.12),top:height*layout.captionTop,
    width:width*(layout.boardWidth-.12),height:height*layout.captionHeight,display:'flex',alignItems:'center',
    justifyContent:'center',pointerEvents:'none'}}>
    <div style={{fontFamily:'Arial, sans-serif',fontSize:width*.0435,fontWeight:800,lineHeight:1.18,
      textAlign:'center',color:'white',textShadow:'0 3px 7px rgba(0,0,0,.95)',WebkitTextStroke:'2px rgba(0,0,0,.85)',
      paintOrder:'stroke fill',padding:'12px 20px',whiteSpace:'normal'}}>{cue.text}</div>
  </div>;
};

export const RankingVideo = ({config}:Props) => {
  if(!config) return null;
  const {assignments}=assignLanes(config.items,config.layout);
  return <AbsoluteFill style={{background:'#34424c'}}>
    <style>{`@font-face{font-family:RankingFont;src:url("${staticFile('fonts/bold.ttf')}");font-weight:900} *{font-family:RankingFont,Arial,sans-serif!important}`}</style>
    {config.video ? <OffthreadVideo src={staticFile(config.video)} style={{width:'100%',height:'100%',objectFit:'cover'}}/> :
      <AbsoluteFill style={{background:'linear-gradient(135deg,#40515d,#94a8ae)'}}/>}
    <div style={{position:'absolute',left:config.width*.05,right:config.width*.05,top:config.height*.06,textAlign:'center',fontFamily:'Arial, sans-serif',fontWeight:900,textShadow:'0 5px 8px #000b'}}>
      <div style={{fontSize:config.width*.049,color:'#fff'}}>{config.titleTop}</div>
      <div style={{fontSize:config.width*.067,color:'#ffeb3b'}}>{config.titleHighlight}</div>
    </div>
    <Board config={config}/>
    {config.items.map((item,index)=><Product key={`${index}-${item.name}`} config={config} item={item} itemIndex={index} lane={assignments[index]}/>)}
    <Subtitle config={config}/>
  </AbsoluteFill>;
};

export const RankingCover = (props:Props) => {
  const c=props.config;
  if(!c)return null;
  return <AbsoluteFill><RankingVideo {...props}/><div style={{position:'absolute',top:c.height*.19,left:c.width*.05,right:c.width*.05,textAlign:'center',fontFamily:'Arial,sans-serif',fontWeight:900,fontSize:c.width*.085,lineHeight:1.12,color:'#ffeb3b',textShadow:'0 4px 10px #000',background:'rgba(0,0,0,.75)',padding:'12px 18px',overflowWrap:'anywhere'}}>{c.cover?.title || c.titleHighlight || c.titleTop}</div></AbsoluteFill>;
};


