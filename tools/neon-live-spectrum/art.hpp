#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>
#include <utility>

constexpr float PI=3.14159265359f;
constexpr int BINS=80, SCOPE=160;
struct Score { float low,mid,high,kick,snare,hat,ki,si,hi,level,phase; float bands[2][BINS],peaks[2][BINS],wave[2][SCOPE]; };
struct V {float x,y,z; V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}V operator-(V b)const{return{x-b.x,y-b.y,z-b.z};} V operator*(float f)const{return{x*f,y*f,z*f};} };
inline V mix(V a,V b,float t){return a*(1-t)+b*t;}
inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V cross(V a,V b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
inline V norm(V a){return a*(1.f/std::sqrt(std::max(.0000001f,dot(a,a))));}
inline float sat(float x){return std::clamp(x,0.f,1.f);}
inline float smooth(float x){x=sat(x);return x*x*(3-2*x);}
inline float rand01(uint32_t a){a^=a>>16;a*=0x7feb352du;a^=a>>15;a*=0x846ca68bu;a^=a>>16;return (a&0xffffff)/16777216.f;}
struct Vert{V p,c;float u=0,v=0;};
using Mesh=std::vector<Vert>;
struct View {V eye,right,up,front;float fov;};
struct Pose {V root,dir,width;float length,wide;};
struct Palette {V a,b,c,hot,sky;};
inline Palette blend(Palette a,Palette b,float h){return {mix(a.a,b.a,h),mix(a.b,b.b,h),mix(a.c,b.c,h),mix(a.hot,b.hot,h),mix(a.sky,b.sky,h)};}
const Palette palettes[]={
 {{.025f,.96f,.83f},{.16f,.38f,1.f},{.97f,.19f,.59f},{1.f,.73f,.37f},{.065f,.075f,.16f}},
 {{.12f,.88f,1.f},{.60f,.17f,1.f},{1.f,.12f,.44f},{1.f,.78f,.42f},{.12f,.045f,.17f}},
 {{1.f,.25f,.09f},{1.f,.62f,.09f},{.12f,.89f,.82f},{1.f,.9f,.64f},{.13f,.055f,.095f}},
 {{.21f,.66f,1.f},{.79f,.17f,.85f},{1.f,.37f,.15f},{.50f,1.f,1.f},{.075f,.06f,.16f}},
 {{.01f,.97f,.77f},{.19f,.52f,1.f},{1.f,.20f,.60f},{.94f,.78f,1.f},{.042f,.092f,.14f}}};
inline V grad(const Palette&p,float u){u=sat(u);return u<.5?mix(p.a,p.b,smooth(2*u)):mix(p.b,p.c,smooth(2*u-1));}
inline void tri(Mesh&m,V a,V b,V c,V ca,V cb,V cc){m.insert(m.end(),{{a,ca},{b,cb},{c,cc}});}
inline void quad(Mesh&m,V a,V b,V c,V d,V ca,V cb,V cc,V cd){tri(m,a,b,c,ca,cb,cc);tri(m,a,c,d,ca,cc,cd);}
inline void line(Mesh&m,V a,V b,float width,V ca,V cb,const View& view){
 V axis=b-a;V side=norm(cross(axis,view.front))*(width*.5f);quad(m,a-side,a+side,b+side,b-side,ca,ca,cb,cb);
}
inline void glint(Mesh&m,V center,V x,V y,V c){
 Vert a{center-x-y,c,-1,-1},b{center+x-y,c,1,-1},d{center-x+y,c,-1,1},e{center+x+y,c,1,1};m.insert(m.end(),{a,b,e,a,e,d});
}
inline Pose pose(int mode,int side,float u,float e,float timbre,float phase,float t){
 float s=side?1.f:-1.f,angle=0;V r,d,w;float len=1,wide=.06f;
 switch(mode){
 case 0: // Fan of cantilevered reeds, with sub-bands at the breast of each wing.
   r={s*(.43f+7.1f*u),-.98f+.95f*std::sin(PI*u),-.7f+.85f*u-1.25f*std::sin(PI*u)};
   d=norm({s*(.11f+1.15f*u+.19f*e),.92f-.22f*u,.17f+.26f*std::sin(3.5f*u+phase*.18f)});
   w=norm({s,.23f*std::sin(PI*u),-.2f});
   len=.15f+(1.04f+3.15f*e)*(.69f+.48f*std::sin(.35f+PI*u))+.28f*e*timbre;wide=.050f;break;
 case 1: // A pair of horizontal helical spectrographs. Each bin extends its own radial key.
   angle=(side?PI:0)+u*PI*2.15f+.50f*std::sin(phase*.24f)+.12f*timbre;
   r={-7.6f+15.2f*u,.38f+std::cos(angle)*.76f,std::sin(angle)*1.15f};
   d=norm({.22f*std::sin(angle+.6f),std::cos(angle+.20f*e),1.28f*std::sin(angle+.20f*e)});
   w={1,.1f*std::sin(angle),.12f*std::cos(angle)};len=.25f+3.12f*e;wide=.087f;break;
 case 2: // Two halves of a freestanding radial spectrum, angled toward the camera.
   angle=s*(.035f+u*PI*.98f)+.12f*std::sin(.17f*phase);
   r={1.02f*std::sin(angle),.65f+.69f*std::cos(angle),.05f+.45f*std::cos(2*angle)};
   d={1.70f*std::sin(angle+.16f*s*e),.94f*std::cos(angle+.16f*s*e),.31f+.26f*std::sin(2*angle+.2f*phase)};
   w=norm({std::cos(angle),-.68f*std::sin(angle),.11f});len=.33f+3.02f*e;wide=.059f+.05f*e;break;
 case 3: // Staggered solid columns, read as a paired stereo skyline.
   r={-7.65f+15.3f*u+.055f*s,-1.72f+.30f*std::sin(PI*u),s*1.42f-1.05f+1.07f*std::sin(1.8f*PI*u+.3f)};
   d={s*(.08f+.29f*timbre)*std::sin(2.6f*u+phase*.20f),1.f,.16f*std::sin(u*5.1f+s)};
   w={1,.02f,.03f};len=.19f+(side?3.95f:4.6f)*e;wide=.081f;break;
 default: // Hanging and rising harmonics make two interlocking strings.
   r={-7.7f+15.4f*u,s*(1.75f+.93f*std::sin(PI*u))+.18f,.85f*std::sin(PI*2*u+.45f*s)};
   d={.25f*std::cos(6*u+.30f*phase),-s*(.89f+.13f*timbre),.72f+.41f*std::sin(PI*u)};
   w={1,.09f*std::sin(5*u),0};len=.18f+2.65f*e;wide=.081f;break;
 }
 return {r,d,w,len,wide};
}
inline Pose interpolate(Pose a,Pose b,float h){return{mix(a.root,b.root,h),mix(a.dir,b.dir,h),norm(mix(a.width,b.width,h)),a.length*(1-h)+b.length*h,a.wide*(1-h)+b.wide*h};}
struct Cue{float time;int shape,palette;};
const Cue cues[]={{0,0,0},{26.8f,4,1},{54.8f,2,2},{81.9f,1,1},{108.2f,3,3},{135.1f,0,2},{159.0f,4,4},{190.4f,1,3},{228.7f,2,1},{260.1f,3,2},{274.3f,0,4},{305.1f,1,1},{321.0f,2,2},{338.0f,4,3},{350.0f,0,0}};
struct Art{
 const Score* frames;int count,f;float t,h;const Score &a;Cue prev,cur;Palette pal;View cam;
 Mesh solid,wire,lights,overlay,overglow,back;
 Art(const Score*s,int n,int frame):frames(s),count(n),f(frame),t(frame/60.f),a(s[frame]){
   int i=0;while(i+1<int(std::size(cues))&&cues[i+1].time<=t)i++;cur=cues[i];prev=cues[std::max(0,i-1)];h=i?smooth((t-cur.time)/1.65f):1;pal=blend(palettes[prev.palette],palettes[cur.palette],h);
   auto shot=[&](int mode){const V points[]={{.2f,2.40f,10.f},{1.65f,2.00f,9.7f},{.58f,2.1f,11.4f},{3.1f,3.2f,11.3f},{.20f,1.75f,9.5f}};return points[mode];};
   V eye=mix(shot(prev.shape),shot(cur.shape),h);eye.x+=.79f*std::sin(.155f*a.phase);eye.y+=.28f*std::sin(.207f*a.phase);eye.z-=.20f*a.kick;V aim{.10f*std::sin(.12f*a.phase),.42f,0};
   cam.eye=eye;cam.front=norm(aim-eye);cam.right=norm(cross(cam.front,{0,1,0}));cam.up=norm(cross(cam.right,cam.front));cam.fov=48.5f;
   solid.reserve(80000);wire.reserve(120000);lights.reserve(8000);
 }
 const Score& ago(int n)const{return frames[std::max(0,f-n)];}
 Pose at(int ch,float u,float e)const{return interpolate(pose(prev.shape,ch,u,e,a.mid,a.phase,t),pose(cur.shape,ch,u,e,a.mid,a.phase,t),h);}
 void sky(){
   constexpr int nx=30,ny=12;
   auto color=[&](float x,float y){
    float l=std::exp(-3.1f*((x+.37f)*(x+.37f)+(y-.08f)*(y-.08f)));
    float r=std::exp(-4.2f*((x-.55f)*(x-.55f)+.63f*(y+.04f)*(y+.04f)));
    float horizon=std::exp(-16.f*(y+.29f)*(y+.29f));
    return V{.006f,.008f,.026f}+pal.sky*(.13f+.62f*l+.31f*r)+pal.a*(.026f*horizon+.039f*l)+pal.c*(.059f*r);
   };
   for(int j=0;j<ny;j++)for(int i=0;i<nx;i++){
    float x=-1+2.f*i/nx,y=-1+2.f*j/ny,X=x+2.f/nx,Y=y+2.f/ny;
    quad(back,{x,y,0},{X,y,0},{X,Y,0},{x,Y,0},color(x,y),color(X,y),color(X,Y),color(x,Y));}
   for(int i=0;i<195;i++){
    float x=(rand01(i*7+3)*2-1)*21,y=rand01(i*17+2)*12-1,z=-3-22*rand01(i*29+9);
    float v=a.bands[i&1][(i*17)%BINS];float rad=.005f+.024f*std::pow(v,2.f);
    glint(lights,{x,y,z},cam.right*rad*1.6f,cam.up*rad,grad(pal,rand01(i+8))*(.21f+.40f*v));}
 }
 void floor(){
   constexpr int nx=64,nz=37;
   std::array<V,nx*nz> point,colour;
   for(int z=0;z<nz;z++){
    const Score& old=ago(std::min(f,z*5));float g=z/float(nz-1);
    for(int i=0;i<nx;i++){
      float u=i/float(nx-1);int b=std::lround(u*(BINS-1));
      float amp=(old.bands[0][b]+old.bands[1][b])*.5f;
      point[z*nx+i]={-10.5f+21*u,-2.20f+.9f*amp*amp,4.0f-g*17.5f};
      colour[z*nx+i]=grad(pal,u)*((.026f+.105f*amp*amp)*(1-.61f*g))+V{.010f,.014f,.034f};
    }}
   for(int z=0;z<nz-1;z++)for(int i=0;i<nx-1;i++){
    int k=z*nx+i;quad(solid,point[k],point[k+1],point[k+1+nx],point[k+nx],colour[k],colour[k+1],colour[k+1+nx],colour[k+nx]);
    float u=i/float(nx-1),depth=1-z/float(nz);V c=grad(pal,u)*(.14f+.38f*depth)*(.24f+.76f*a.level);
    V lift{0,.012f,0};
    if(z%2==0)line(wire,point[k]+lift,point[k+1]+lift,.012f,c,c,cam);
    if(i%4==0)line(wire,point[k]+lift,point[k+nx]+lift,.007f,c*.54f,c*.54f,cam);
   }
 }
 // Two sweeping sheets are a rolling stereo spectrogram. The front edge is now;
 // folds farther into the frame remember progressively older frequency bands.
 void vault(){
   constexpr int cols=47,rows=17;
   for(int ch=0;ch<2;ch++){
     std::array<V,cols*rows> pt,col;
     float side=ch?1.f:-1.f;
     for(int j=0;j<rows;j++){
       float z=j/float(rows-1);const auto& hist=ago(j*5);
       for(int i=0;i<cols;i++){
         float u=i/float(cols-1),th=.12f+1.36f*u+.12f*z;
         int bin=std::lround(u*(BINS-1));float e=hist.bands[ch][bin];
         float fold=.32f*std::sin(10.f*u-5.8f*z+hist.phase*.11f)+1.30f*e;
         int k=j*cols+i;
         pt[k]={side*((10.8f+1.15f*z)*std::cos(th)+fold*std::sin(th)*.56f),
           -1.85f+(6.6f+.70f*z)*std::sin(th)+fold*.77f,
           -5.95f-8.2f*z+.77f*std::sin(4.3f*u-3.5f*z)};
         V dye=grad(pal,ch?.18f+u*.82f:(1-u)*.78f);
         col[k]=dye*((.075f+.30f*e*e)*(1.f-.46f*z))+pal.sky*.22f;
       }
     }
     for(int j=0;j<rows-1;j++)for(int i=0;i<cols-1;i++){
       int k=j*cols+i, n=cols;
       quad(solid,pt[k],pt[k+1],pt[k+1+n],pt[k+n],col[k],col[k+1],col[k+1+n]*.90f,col[k+n]*.90f);
       if(j%2==0)line(wire,pt[k]+V{0,0,.025f},pt[k+1]+V{0,0,.025f},j==0?.024f:.012f,col[k]*(j==0?2.7f:1.13f),col[k+1]*(j==0?2.7f:1.13f),cam);
       if(i%5==0)line(wire,pt[k]+V{0,0,.025f},pt[k+n]+V{0,0,.025f},.017f,col[k]*1.5f,col[k+n]*1.5f,cam);
     }
   }
 }
 void reeds(){
   for(int s=0;s<2;s++){
    V prevRoot{},prevMid{},prevTip{},prevColor{};
    for(int i=0;i<BINS;i++){
     float u=i/float(BINS-1),e=a.bands[s][i],peak=a.peaks[s][i];auto p=at(s,u,e);
     V rgb=grad(pal,s==0?u*.84f:.16f+u*.84f);
     V dir=norm(p.dir), width=norm(p.width-dir*dot(p.width,dir)),deep=norm(cross(width,dir));
     V bend=deep*(.09f+.23f*e)*std::sin(PI*u+.24f*a.phase+(s?0:1.f));
     V tip=p.root+p.dir*p.length+bend,mid=p.root+p.dir*(p.length*.47f)+bend*.13f;
     V colRoot=rgb*(.11f+.13f*e)+V{.015f,.021f,.042f},colMid=rgb*(.43f+.46f*e),colTip=mix(rgb,pal.hot,.12f+.28f*e)*(.60f+.44f*e);
     std::array<V,4> base,body,top;
     for(int k=0;k<4;k++){float theta=k*PI*.5f+.32f;V profile=width*(std::cos(theta)*p.wide)+deep*(std::sin(theta)*(.084f+.066f*e));
      base[k]=p.root+profile*.64f;body[k]=mid+profile*1.30f;top[k]=tip+profile*(.43f+.30f*e);}
     for(int k=0;k<4;k++){int k2=(k+1)%4;float shade=.44f+.53f*std::max(0.f,dot(norm((body[k]+body[k2])*.5f-mid),norm({-.4f,.64f,.82f})));
      quad(solid,base[k],base[k2],body[k2],body[k],colRoot*shade,colRoot*shade,colMid*shade,colMid*shade);
      quad(solid,body[k],body[k2],top[k2],top[k],colMid*shade,colMid*shade,colTip*shade,colTip*shade);}
     quad(solid,top[0],top[1],top[2],top[3],colTip,colTip,colTip,colTip);
     line(wire,base[0],body[0],.012f,colRoot,colMid*.91f,cam);line(wire,body[0],top[0],.014f,colMid*.91f,colTip,cam);
     V marker=p.root+p.dir*(p.length+.09f+std::max(0.f,peak-e)*1.9f)+bend;
     V ct=mix(rgb,{1,.96f,.9f},.17f+.5f*peak)*(.45f+.52f*peak);
     line(wire,marker-width*(p.wide*.86f),marker+width*(p.wide*.86f),.030f,ct,ct,cam);
     if(i%3==0)glint(lights,tip,cam.right*.12f,cam.up*.07f,colTip*(.23f+.55f*e*e));
     if(i){V offset=deep*.015f;
       quad(solid,prevRoot, p.root,mid+offset,prevMid,prevColor*.049f,rgb*.055f,rgb*(.12f+.10f*e),prevColor*.19f);
       line(wire,prevTip,tip,.012f,prevColor*.39f,colTip*.44f,cam);
       line(wire,prevRoot,p.root,.024f,prevColor*.32f,colRoot,cam);}
     prevRoot=p.root;prevMid=mid;prevTip=tip;prevColor=rgb;
    }
   }
 }
 void heart(){
   constexpr int nx=32,ny=13;std::array<V,(ny+1)*(nx+1)> P,C;
   float sz=.40f+.38f*a.low+.37f*a.kick;V ctr{0,.30f+.16f*a.mid,1.31f};
   for(int j=0;j<=ny;j++)for(int i=0;i<=nx;i++){
    float u=i/float(nx),v=j/float(ny),lon=2*PI*u+.31f*a.phase+.12f*std::sin(PI*2*v),lat=PI*v;
    int b=std::min(BINS-1,int(std::abs(std::sin(PI*u))*49+v*24));float amp=a.bands[i<nx/2?0:1][b];
    V n{std::sin(lat)*std::cos(lon),std::cos(lat),std::sin(lat)*std::sin(lon)};
    float rad=sz*(.68f+.57f*amp+.065f*std::sin(lon*6+lat*3));int k=j*(nx+1)+i;
    P[k]=ctr+V{n.x*rad,n.y*rad*1.12f,n.z*rad};
    float sh=.14f+.59f*std::max(0.f,dot(n,norm({-.43f,.71f,.60f})));
    C[k]=mix(grad(pal,.20f+.65f*v),pal.hot,amp*.30f)*sh+V{.012f,.015f,.023f};}
   for(int j=0;j<ny;j++)for(int i=0;i<nx;i++){
    int k=j*(nx+1)+i,n=nx+1;
    tri(solid,P[k],P[k+1],P[k+n],C[k],C[k+1],C[k+n]);
    tri(solid,P[k+1],P[k+1+n],P[k+n],C[k+1]*.83f,C[k+n+1]*.83f,C[k+n]*.83f);
    if(j%2==1)line(wire,P[k],P[k+1],.012f,C[k]*1.8f,C[k+1]*1.8f,cam);
    if(i%4==0)line(wire,P[k],P[k+n],.010f,C[k]*1.7f,C[k+n]*1.7f,cam);}
   glint(lights,ctr,cam.right*sz*2.f,cam.up*sz*1.5f,pal.hot*(.09f+.20f*a.kick));
 }
 void transients(){
   for(int age=0;age<=std::min(f,51);age++){
    auto &event=ago(age);float u=age/60.f;
    if(event.ki>.26f){float radius=.12f+u*(7.8f+.9f*event.ki);float v=event.ki*std::exp(-3.8f*u);V c=mix(pal.a,pal.hot,.23f)*v;
     V last{};for(int j=0;j<=84;j++){float th=j*2*PI/84;V q{std::cos(th)*radius,-1.10f-.52f*u+.11f*std::sin(3*th+u*12)*std::sin(PI*sat(u/.7f)),std::sin(th)*radius*.76f+.6f};
       if(j)line(wire,last,q,.020f+.055f*v,c,c,cam);last=q;}}
    if(event.si>.35f&&age<39){for(int z=0;z<27;z++){uint32_t seed=uint32_t(f-age)*1031u+uint32_t(z)*17u;
      float theta=2*PI*rand01(seed),dy=rand01(seed+2)*1.63f-.40f,speed=(1.9f+6.8f*rand01(seed+5))*event.si;
      V dir=norm({std::cos(theta),dy,std::sin(theta)});V origin{0,.32f,1.34f};
      V q=origin+dir*(.61f+speed*u)+V{0,-1.9f*u*u,0};float life=1-age/39.f;
      V c=mix(pal.c,pal.hot,rand01(seed+1))*(life*event.si);
      line(wire,q-dir*(.05f+.29f*life),q,.016f,c*.09f,c*1.2f,cam);glint(lights,q,cam.right*.065f,cam.up*.065f,c*.63f);}}
    if(event.hi>.32f&&age<22){for(int j=0;j<9;j++){uint32_t seed=uint32_t(f-age)*911u+j*41;int side=j&1,bin=46+int(rand01(seed)*33);
      float e=event.bands[side][bin];Pose p=at(side,bin/79.f,e);V pos=p.root+p.dir*(p.length+.08f)+V{(rand01(seed+2)-.5f)*u*1.5f,u*2.85f,u*.3f};
      V color=mix(pal.a,{1,1,1},.54f)*event.hi*(1-age/22.f);
      glint(lights,pos,cam.right*(.045f+.090f*event.hi),cam.up*.048f,color*.92f);}}
   }
 }
 void scopes(){
   auto bar=[&](V p,V q,float w,V ca,V cb){V d=q-p;V side=norm({-d.y,d.x,0})*(w*.5f);quad(overlay,p-side,p+side,q+side,q-side,ca,ca,cb,cb);};
   for(int ch=0;ch<2;ch++){float L=ch?.045f:-.948f,R=ch?.948f:-.045f;
    V color=ch?mix(pal.c,pal.hot,.27f):mix(pal.a,{.68f,.97f,1.f},.22f);
    float y=-.792f;
    bar({L,y,0},{R,y,0},.0016f,color*.18f,color*.18f);
    for(int layer=2;layer>=0;layer--){auto &data=ago(layer*3);V prevP{};
      for(int i=0;i<SCOPE;i++){float x=i/float(SCOPE-1);float v=data.wave[ch][i];float env=.55f+.45f*std::sin(PI*x);
       V p{L+(R-L)*x,y+v*.090f*env-layer*.008f,0};
       V col=color*(layer?.13f/layer:.84f)+V{.13f,.13f,.16f}*(layer?0.f:1.f);
       if(i)bar(prevP,p,layer?.00145f:.00335f,col,col);prevP=p;}}
   }
 }
 void build(){sky();floor();vault();reeds();heart();transients();scopes();}
};
