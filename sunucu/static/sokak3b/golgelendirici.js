/*
 * GLSL parçaları: ıslak asfalt, su yüzeyi, yağmur, gökyüzü ve kamera efekti.
 * Dünya eksenleri metre; kamera -z yönüne bakar. "ileri" uzaklık d = -z.
 */
export const ORTAK = /* glsl */`
float h11(float p){ p=fract(p*.1031); p*=p+33.33; return fract(p*(p+p)); }
float h21(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
vec3 h32(vec2 p){ vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973)); q+=dot(q,q.yxz+33.33); return fract((q.xxy+q.yzz)*q.zyx); }
float gur(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y); }
float fbm(vec2 p){ float a=.5,s=0.; for(int i=0;i<4;i++){ s+=a*gur(p); p=mat2(1.6,1.2,-1.2,1.6)*p; a*=.5; } return s; }
// yağmur damlalarının yüzeyde açtığı halkalar: eğim döndürür
vec2 halka(vec2 p,float t,float guc){
  vec2 n=vec2(0);
  for(int k=0;k<2;k++){
    vec2 q=p*(2.1+float(k)*1.3)+float(k)*17.3, c=floor(q);
    for(int i=-1;i<=1;i++) for(int j=-1;j<=1;j++){
      vec2 g=c+vec2(i,j); vec3 h=h32(g+float(k)*31.7); float s=t*(.9+.5*h.x)+h.y*9., fr=fract(s);
      vec3 m=h32(g+floor(s)*7.13); if(m.z>guc) continue;
      vec2 d=q-(g+.15+.7*m.xy); float r=length(d)+1e-4, w=(r-fr*1.05)*17.;
      n+=d/r*sin(w)*exp(-w*w*.16)*(1.-fr)*(1.-fr);
    }
  }
  return n;
}`;

/** MeshLambertMaterial'ı ıslak zemine çevirir (parlaklık ayna görüntüsünden ve lambalardan gelir). tip: 0 asfalt, 1 kaldırım, 2 rampa */
export function zeminYap(mat, U, tip) {
  mat.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, U);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vDun;').replace('#include <project_vertex>', '#include <project_vertex>\nvDun=(modelMatrix*vec4(transformed,1.)).xyz;');
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', /* glsl */`#include <common>
#define TIP ${tip}
varying vec3 vDun; uniform sampler2D uAsf,uYan; uniform mat4 uYM; uniform float uT,uIslak,uYagis; uniform vec4 uArac[14],uLamba[10]; uniform vec3 uDuk[24];
${ORTAK}
float serit(float x,float m,float g){ float w=fwidth(x)*.8; return 1.-smoothstep(g-w,g+w,abs(x-m)); }
vec3 gN; float gBirik,gPar,gAo;`)
      .replace('#include <map_fragment>', /* glsl */`
vec2 P=vDun.xz; float d=-vDun.z, ax=abs(vDun.x), uz=length(vDun-cameraPosition);
vec3 as=texture2D(uAsf,P*.27).rgb, as2=texture2D(uAsf,P*.071+.37).rgb;
float genis=fbm(P*vec2(.22,.13)+3.1), orta=gur(P*1.1);
float ys=as.g, yakin=exp(-uz*.03);
vec3 alb; gPar=0.;
#if TIP==1
  vec2 k=P/vec2(.4,.4); vec2 kc=floor(k), kf=fract(k); float derz=smoothstep(.0,.05,min(min(kf.x,1.-kf.x),min(kf.y,1.-kf.y)));
  float ton=h21(kc); alb=mix(vec3(.16,.155,.15),vec3(.25,.235,.22),ton)*(.75+.5*as.r)*mix(1.,mix(.55,1.,derz),clamp(yakin*1.6,0.,1.)); ys=mix(.1,ys*.4+.5,derz);
#else
  alb=vec3(.056,.057,.061)*(.55+.9*as.r)*(.72+.6*genis); alb=mix(alb,alb*.35,as.b*.9);
  float yama=step(.72,h21(floor(P/vec2(5.3,7.7))))*step(.5,fract(P.x/5.3)); alb*=1.-.28*yama;
  float serI=ax<6.2?mod(ax,3.)-1.6:ax-8.7; float iz=exp(-pow((abs(serI)-.75)/.28,2.)); alb*=1.-.22*iz; alb*=1.-.2*exp(-pow(serI/.35,2.));
  float bz=0., gorun=smoothstep(.30,.62,as2.r*.55+orta*.4+as.g*.2);
  bool ana=ax<6.05&&(d<40.||d>50.);
  if(ana){
    bz=max(bz,serit(ax,.13,.055)); bz=max(bz,serit(ax,5.72,.06));
    if(d<15.2||d>21.) bz=max(bz,serit(ax,3.15,.06)*step(fract(d/6.),.5));
    if(vDun.x>.35&&ax<5.65) bz=max(bz,serit(d,17.1,.2));
    if(vDun.x<-.35&&ax<5.65) bz=max(bz,serit(d,74.2,.2));
  } else if(ax>7.2&&ax<12.2){
    if(d>36.&&d<38.6&&d>0.) bz=max(bz,step(fract((ax-7.3)/1.),.5)); if(d>51.4&&d<54.) bz=max(bz,step(fract((ax-7.3)/1.),.5));
    if(vDun.x>0.) bz=max(bz,serit(d,35.1,.18)*step(ax,10.)); else bz=max(bz,serit(d,55.2,.18)*step(ax,10.));
    if(d<34.||d>57.) bz=max(bz,serit(ax,7.42,.05));
  }
  alb=mix(alb,vec3(.36,.36,.34)*(.6+.6*as.r),bz*gorun*.9);
#endif
// birikinti: çukurlar ve bordür dipleri
float cuk=fbm(P*vec2(.42,.24)+11.); float bord=0.;
#if TIP==0
  bord=.17*exp(-pow((ax-12.0)/.45,2.))+.15*exp(-pow((ax-7.45)/.4,2.))+(d<18.?.12*exp(-pow((ax-5.95)/.5,2.)):0.);
#endif
gBirik=smoothstep(.555,.63,cuk+bord+.025*uYagis+(ys-.5)*-.05)*smoothstep(.45,.95,uIslak);
#if TIP==2
  gBirik*=.25;
#endif
#if TIP==0
  for(int i=0;i<3;i++){ vec2 m=i==0?vec2(3.25,-11.6):i==1?vec2(-2.9,-13.9):vec2(-9.2,-22.); vec2 q=P-m; float r=length(q); float ic=smoothstep(.36,.34,r); alb=mix(alb,vec3(.05)*(.6+.5*step(.5,fract(q.x*9.))*step(.5,fract(q.y*9.))),ic*.8); alb*=1.-.75*smoothstep(.03,.0,abs(r-.37)); }
#endif
float is=uIslak*(.75+.25*genis);
alb*=mix(1.,.36,is); alb=mix(alb,alb*.62,gBirik);
// araçların altındaki karanlık
gAo=1.;
for(int i=0;i<14;i++){ vec4 a=uArac[i]; vec2 q=abs(P-a.xy)/a.zw; float m=max(length(q*vec2(.9,.97)),max(q.x,q.y)*.92); gAo*=mix(.10,1.,smoothstep(.78,1.42,m)); }
diffuseColor.rgb=alb;`)
      .replace('#include <normal_fragment_maps>', /* glsl */`
vec2 e=vec2(.0035,0.); float hx=texture2D(uAsf,P*.27+e.xy).g-as.g, hy=texture2D(uAsf,P*.27+e.yx).g-as.g;
vec2 eg=vec2(hx,hy)*-1.5*yakin*(1.-gBirik)*mix(1.,.55,is);
float rk=exp(-uz*.032)*uYagis; if(rk>.02&&uIslak>.4) eg+=halka(P,uT,.25+.6*uYagis)*(.05+.2*gBirik)*min(1.,rk*1.8);
eg+=gBirik*(vec2(gur(P*3.+uT*.7),gur(P*3.-uT*.6+9.))-.5)*.02;
vec3 gYuz=inverseTransformDirection(normal,viewMatrix); gN=normalize(gYuz+vec3(eg.x,0.,eg.y));
normal=normalize((viewMatrix*vec4(gN,0.)).xyz);`)
      .replace('#include <emissivemap_fragment>', /* glsl */`
{
  vec3 V=normalize(cameraPosition-vDun); vec4 r=uYM*vec4(vDun,1.); vec2 ruv=r.xy/r.w;
  float puru=mix(1.,.06,gBirik), bk=min(1.,14./uz);
  ruv+=(gN.xz-gYuz.xz)*vec2(.12,.5)*mix(.55,1.,gBirik)*bk;
  float gz=h21(gl_FragCoord.xy); vec3 top=vec3(0); float ag=0.;
  for(int i=0;i<6;i++){ float o=(float(i)+gz)/6.-.42; float w=exp(-o*o*5.); vec2 u=ruv+vec2((h11(gz*7.+float(i))-.5)*.02,o*.36)*puru*mix(.55,1.,bk); vec3 c=textureLod(uYan,clamp(u,.002,.998),mix(.3,2.4,puru)).rgb; top+=min(c,vec3(14.))*w; ag+=w; }
  top/=ag;
  float F=mix(.085,.13,gBirik)+.9*pow(1.-clamp(dot(V,gN),0.,1.),4.4);
  float kat=mix(1.05*is,1.3,gBirik)*mix(.06,1.,uIslak);
  #if TIP==1
    kat*=.75;
  #endif
  #if TIP==2
    kat*=.45*smoothstep(-5.5,0.,vDun.y);
  #endif
  // ıslak yüzeyde lambalardan gelen dağınık parlama
  float us=mix(26.,220.,gBirik)*mix(.5,1.,is); vec3 par=vec3(0);
  for(int i=0;i<8;i++){ vec3 l=uLamba[i].xyz-vDun; float r2=dot(l,l); l/=sqrt(r2); vec3 hv=normalize(l+V); par+=vec3(1.,.79,.55)*pow(max(dot(gN,hv),0.),us)*uLamba[i].w/r2*smoothstep(.15,.6,l.y); }
  totalEmissiveRadiance+=par*F*.55*is*(us+8.)*.012;
  totalEmissiveRadiance+=top*F*kat;
  // dükkân vitrinlerinin kaldırıma vuran ışığı
  if(ax>7.&&vDun.y>-.1){ float di=clamp(d/8.,0.,11.49); int yn=vDun.x>0.?12:0; int i0=int(floor(di)); vec3 dc=mix(uDuk[yn+i0],uDuk[yn+min(i0+1,11)],smoothstep(.2,.8,fract(di))); totalEmissiveRadiance+=dc*alb*2.6*exp(-max(0.,16.-ax)*.42); }
}`);
    s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', 'outgoingLight*=gAo;\n#include <opaque_fragment>');
  };
  mat.customProgramCacheKey = () => 'zemin' + tip;
  return mat;
}

export const SU = {
  vertexShader: /* glsl */`varying vec3 vDun; varying float vUz; void main(){ vec4 w=modelMatrix*vec4(position,1.); vDun=w.xyz; vec4 m=viewMatrix*w; vUz=-m.z; gl_Position=projectionMatrix*m; }`,
  fragmentShader: /* glsl */`
varying vec3 vDun; varying float vUz; uniform sampler2D uYan; uniform mat4 uYM; uniform float uT,uYagis,uAcik; uniform vec3 fogColor; uniform float fogDensity; uniform vec3 uUyari;
${ORTAK}
float yolY(float d){ return d<37.?-4.8*(d-19.)/18.:d<=53.?-4.8:-4.8*(71.-d)/18.; }
void main(){
  vec2 P=vDun.xz; float d=-vDun.z, der=vDun.y-yolY(d); if(der<.004) discard;
  vec3 V=normalize(cameraPosition-vDun);
  float t=uT; vec2 q=P*vec2(1.1,.8);
  vec2 eg=(vec2(gur(q*1.6+vec2(t*.35,t*.2)),gur(q*1.6+vec2(7.-t*.3,t*.25)))-.5)*.05+(vec2(gur(q*4.7-t*.6),gur(q*4.7+vec2(3.,t*.7)))-.5)*.035;
  float yk=exp(-max(0.,vUz-12.)*.03); eg+=halka(P,t,.3+.6*uYagis)*.17*uYagis*yk; eg*=smoothstep(0.,.25,der)*.8+.2;
  vec3 N=normalize(vec3(eg.x,1.,eg.y)); vec4 r=uYM*vec4(vDun,1.); vec2 uv=r.xy/r.w+eg*vec2(.35,1.1)*min(1.,16./vUz);
  float gz=h21(gl_FragCoord.xy+fract(t)*37.); vec3 yan=vec3(0); float ag=0.;
  for(int i=0;i<5;i++){ float o=(float(i)+gz)/5.-.45, w=exp(-o*o*6.); yan+=min(textureLod(uYan,clamp(uv+vec2(0.,o*.05),.002,.998),1.).rgb,vec3(12.))*w; ag+=w; } yan/=ag;
  float F=.025+.975*pow(1.-clamp(dot(V,N),0.,1.),5.);
  float golge=smoothstep(41.5,37.,d); float bul=fbm(P*.6+t*.05);
  vec3 cam=vec3(.052,.043,.031)*(.75+.6*bul)*(.16+.55*golge+uAcik);
  float kop=smoothstep(.09,.0,der)*(.45+.55*gur(P*7.+t*.4)); 
  float yuz=smoothstep(.68,.76,fbm(P*vec2(1.7,2.3)+vec2(t*.03,-t*.02)))*.35;
  cam=mix(cam,vec3(.17,.16,.14)*(.3+.7*golge),clamp(kop*.55+yuz*.35,0.,1.));
  vec3 c=cam+yan*F*1.25+uUyari*.012*golge;
  float a=clamp(mix(1.-exp(-der*5.5),1.,F*.8),0.,1.); a=max(a,kop*.4);
  float sis=1.-exp(-fogDensity*fogDensity*vUz*vUz); c=mix(c,fogColor,sis);
  gl_FragColor=vec4(c,a);
}` };

const LAMBA_TOPLA = /* glsl */`
uniform vec4 uLamba[10]; 
vec3 lambaIsigi(vec3 p){ vec3 s=vec3(0); for(int i=0;i<10;i++){ vec3 v=uLamba[i].xyz-p; float r2=dot(v,v); float c=clamp(v.y/sqrt(r2),0.,1.); s+=vec3(1.,.8,.55)*uLamba[i].w*smoothstep(.12,.75,c)/(r2+1.5); } return s; }`;

export const YAGMUR = {
  vertexShader: /* glsl */`
attribute vec4 rast; uniform float uT,uYagis,uPx; varying vec3 vR; varying vec2 vU; ${LAMBA_TOPLA}
void main(){
  float hiz=8.4+1.6*rast.w, boyH=15., yy=mod(rast.y*boyH-uT*hiz,boyH);
  float dd=1.6+pow(rast.z,1.45)*46.; vec3 yon=normalize(vec3(-.13-.05*rast.w,-1.,.03));
  vec3 m=vec3((rast.x-.5)*(7.+dd*1.35),yy-1.2,-dd); m.xz+=yon.xz/abs(yon.y)*(boyH-yy);
  float uzak=dd; float boy=hiz*.021*(.8+.5*uYagis); vec3 B=normalize(cameraPosition-m); vec3 yanv=normalize(cross(yon,B));
  float en=.0028, enp=max(en,uzak*uPx*.55); vec3 p=m+yon*boy*(position.y)+yanv*enp*position.x;
  float gor=step(rast.w*.98+.01,uYagis*.9+.1)*step(.001,uYagis);
  vR=(vec3(.055,.066,.085)+lambaIsigi(m)*.016)*(en/enp)*gor*smoothstep(1.4,3.2,dd); vU=position.xy;
  gl_Position=projectionMatrix*viewMatrix*vec4(p,1.); if(gor<.5) gl_Position=vec4(2.,2.,2.,1.);
}`,
  fragmentShader: /* glsl */`varying vec3 vR; varying vec2 vU; void main(){ float a=max(0.,1.-vU.x*vU.x)*smoothstep(0.,.25,vU.y)*(1.-smoothstep(.6,1.,vU.y)); gl_FragColor=vec4(max(vR,0.)*a*2.6,1.); }` };

export const SICRAMA = {
  vertexShader: /* glsl */`
attribute vec4 rast; uniform float uT,uYagis,uSu; varying vec2 vU; varying float vF; varying vec3 vR; ${ORTAK} ${LAMBA_TOPLA}
float yolY(float d){ return (d<19.||d>71.)?0.:d<37.?-4.8*(d-19.)/18.:d<=53.?-4.8:-4.8*(71.-d)/18.; }
void main(){
  float s=uT*(2.6+1.4*rast.w)+rast.z*13., f=fract(s); vec3 h=h32(vec2(rast.x*91.+floor(s)*3.7,rast.y*57.+floor(s)));
  float d=7.5+h.y*h.y*36., x=(h.x-.5)*min(27.,5.+d*1.15), y=0.; if(abs(x)<6.) y=max(yolY(d),uSu); else if(abs(x)<7.2&&d>9.) y=.18; else if(abs(x)>12.2) y=.16;
  float gor=step(rast.w,uYagis); if(d>40.&&d<50.&&abs(x)<6.6) y=0.;
  float b=(.04+.06*h.z)*(.5+f*.8); vec3 m=vec3(x,y+.005,-d); vec4 mv=viewMatrix*vec4(m,1.); mv.xy+=position.xy*vec2(b*1.5,b*1.25); vU=position.xy; vF=f; vR=(vec3(.05,.06,.075)+lambaIsigi(m)*.02)*gor; gl_Position=projectionMatrix*mv; if(gor<.5) gl_Position=vec4(2.,2.,2.,1.);
}`,
  fragmentShader: /* glsl */`varying vec2 vU; varying float vF; varying vec3 vR; void main(){ vec2 p=vU; float a=0.; float tac=abs(length(vec2(p.x,(p.y-.05)*1.25))-.25-.55*vF); a+=(1.-smoothstep(0.,.2,tac))*step(0.,p.y)*(.6+.4*sin(atan(p.y,p.x)*9.)); a+=(1.-smoothstep(0.,.16,length(p-vec2(.0,.25+.5*vF))))*(1.-vF); gl_FragColor=vec4(max(vR*a,0.)*(1.-vF)*(1.-vF)*1.5,1.); }` };

export const GOK = {
  vertexShader: `varying vec3 vY; void main(){ vY=normalize(position); vec4 p=projectionMatrix*mat4(mat3(viewMatrix))*vec4(position,1.); gl_Position=p.xyww; }`,
  fragmentShader: /* glsl */`varying vec3 vY; uniform float uT,uYagis; uniform vec3 fogColor; ${ORTAK}
void main(){ vec3 y=normalize(vY); float h=max(y.y,0.); vec2 q=y.xz/(h+.22); float b=fbm(q*1.1+uT*.006), b2=fbm(q*2.7-uT*.01+5.); float bul=smoothstep(.25,.8,b*.7+b2*.35);
 vec3 ust=mix(vec3(.018,.028,.052),vec3(.030,.040,.060),bul), al=mix(vec3(.05,.062,.088),vec3(.088,.082,.084),bul); vec3 c=mix(al,ust,smoothstep(0.,.55,h)); c=mix(c,fogColor,exp(-h*mix(14.,7.,uYagis))); gl_FragColor=vec4(c,1.); }` };

export const EKRAN_V = `varying vec2 vUv; void main(){ vUv=position.xy*.5+.5; gl_Position=vec4(position.xy,0.,1.); }`;
export const KUCULT = /* glsl */`varying vec2 vUv; uniform sampler2D tS; uniform vec2 px; uniform float ilk;
vec3 al(vec2 o){ vec3 c=min(texture2D(tS,vUv+o*px).rgb,vec3(40.)); if(ilk>.5){ float l=max(c.r,max(c.g,c.b)); c*=max(0.,l-.55)/max(l,1e-3); c/=1.+l*.06; } return c; }
void main(){ vec3 c=al(vec2(0))*.25; c+=(al(vec2(1,1))+al(vec2(-1,1))+al(vec2(1,-1))+al(vec2(-1,-1)))*.125; c+=(al(vec2(2,0))+al(vec2(-2,0))+al(vec2(0,2))+al(vec2(0,-2)))*.0625; gl_FragColor=vec4(c,1.); }`;
export const BUYUT = /* glsl */`varying vec2 vUv; uniform sampler2D tS; uniform vec2 px; uniform float guc;
void main(){ vec3 c=texture2D(tS,vUv).rgb*.25; for(int i=0;i<4;i++){ float a=1.5708*float(i); vec2 k=vec2(cos(a),sin(a)); c+=texture2D(tS,vUv+k*px).rgb*.125; vec2 e=vec2(k.x-k.y,k.x+k.y); c+=texture2D(tS,vUv+e*px).rgb*.0625; } gl_FragColor=vec4(c*guc,1.); }`;

export const SON = /* glsl */`varying vec2 vUv; uniform sampler2D tS,tB,tC; uniform float uT,uYagis,en,uPoz; ${ORTAK}
// kamera camındaki damlalar: xy kırılma, z örtme
vec3 camDamla(vec2 uv){
  vec3 s=vec3(0);
  for(int k=0;k<2;k++){
    float olc=k==0?7.:15.; vec2 q=uv*vec2(en,1.)*olc; q+=float(k)*5.7; vec2 c=floor(q), f=fract(q)-.5; vec3 h=h32(c+3.*float(k)); float om=uT*(.035+.05*h.x)+h.y*7.; vec3 m=h32(c+floor(om)*5.1); float fr=fract(om);
    if(m.z>(k==0?.07:.15)*uYagis) continue; vec2 o=(m.xy-.5)*.55; float r=(.07+.15*m.x)*smoothstep(0.,.06,fr)*smoothstep(1.,.8,fr); vec2 d=(f-o)*vec2(1.,.86); d.x+=.05*sin(f.y*9.+h.x*6.)*r*4.; float l=length(d); float a=smoothstep(r,r*.82,l); s=mix(s,vec3(d/max(r,1e-3),1.),a);
  }
  return s;
}
vec3 aces(vec3 x){ return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.); }
void main(){
  vec2 uv=vUv, m=uv-.5; vec3 dm=camDamla(uv); vec3 c;
  float ca=.0013*dot(m,m); c=vec3(texture2D(tS,uv+m*ca).r,texture2D(tS,uv).g,texture2D(tS,uv-m*ca).b);
  if(dm.z>.01){ float l=length(dm.xy); vec2 k=uv-dm.xy*vec2(.05/en,.06)*(.5+l*l*1.4); vec3 ic=texture2D(tC,clamp(k,0.,1.)).rgb*1.0+texture2D(tS,clamp(k,0.,1.)).rgb*.35; ic*=mix(1.05,.72,smoothstep(.5,1.,l)); c=mix(c,ic,dm.z*.62); }
  c+=texture2D(tB,uv).rgb*(.17+.05*uYagis);
  c*=uPoz*(1.-.55*smoothstep(.25,.95,length(m*vec2(1.05,1.))*1.35));
  c=aces(c); float l=dot(c,vec3(.3,.59,.11)); c=mix(c,vec3(l)*vec3(.94,1.,1.07),.14); c=pow(c,vec3(1./2.2));
  c+=(h21(gl_FragCoord.xy+fract(uT*7.)*91.)-.5)*(.030-.018*l);
  gl_FragColor=vec4(c,1.);
}`;
