// Simple-batch glue for the shared reelfx module: music bed ducked under the voice
// and an optional punch-in camera for the full-screen speaker.
import React,{useMemo} from 'react';
import {Audio,OffthreadVideo,staticFile,useCurrentFrame,useVideoConfig} from 'remotion';
import {cameraScale,gradeFilter,musicVolume,planCamera,Vignette,voiceSpans,type WordTiming} from './reelfx';
import type {Project} from '../types';

const ms=(s:number)=>Math.round(s*1000);
const speechOf=(p:Project):WordTiming[]=>p.captions.flatMap(c=>c.words?.length?c.words.map(w=>({text:w.text,startMs:ms(w.start),endMs:ms(w.end)})):[]);

export const MusicBed:React.FC<{p:Project}>=({p})=>{
  const spans=useMemo(()=>voiceSpans(speechOf(p),p.captions.map(c=>({startMs:ms(c.start),endMs:ms(c.end)}))),[p]);
  if(!p.music)return null;
  const m=p.music;const total=Math.round(p.durationSeconds*p.fps);
  return <Audio src={staticFile(m.src)} loop={m.loop??true} trimBefore={m.trimBefore?Math.round(m.trimBefore*p.fps):undefined} volume={f=>musicVolume(f,p.fps,total,spans,m)}/>;
};

/** Full-frame speaker video. Without speaker.camera it renders exactly as before. */
export const Speaker:React.FC<{p:Project}>=({p})=>{
  const f=useCurrentFrame();const {fps,durationInFrames}=useVideoConfig();const cam=p.speaker.camera;
  const shots=useMemo(()=>cam?planCamera({fps,fullRuns:[{start:0,end:durationInFrames}],cueMs:p.captions.map(c=>ms(c.start)),camera:cam}):[],[cam,fps,durationInFrames,p.captions]);
  const zoom=cam?cameraScale(shots,f,cam):1;
  const video=<OffthreadVideo src={staticFile(p.speaker.src)} style={{width:'100%',height:'100%',objectFit:'cover',transform:`translate(${p.speaker.x}px,${p.speaker.y}px) scale(${p.speaker.scale})`,transformOrigin:'center center'}}/>;
  if(!cam)return video;
  return <>
    <div style={{position:'absolute',inset:0,transform:`scale(${zoom})`,transformOrigin:'50% 35%',filter:gradeFilter(cam)}}>{video}</div>
    <Vignette camera={cam} amount={1}/>
  </>;
};
