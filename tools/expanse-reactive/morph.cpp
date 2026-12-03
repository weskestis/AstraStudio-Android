#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <vector>
#include <omp.h>

struct Control { float kick,snare,air,sub,jaw,timbre,drive,curl,snap,ageA,powerA,ageB,powerB; };
struct Vertex { float x,y,light; };
static constexpr double pi=3.141592653589793;
static double sq(double a){ return a*a; }
static double softEdge(double x,double delta){
    if(delta==0) return x;
    double room=std::max(0.000001,(delta>0?1.0-x:1.0+x)*.97);
    return x + delta / std::sqrt(1+sq(delta/room));
}
static double ring(double r, double age, double strength) {
    if(age>0.81 || strength<.01) return 0;
    double d=(r-.1-1.70*age)/.115;
    return strength*std::exp(-3.4*age-0.75*d*d)*std::cos(2.2*d);
}
static Vertex mapPoint(double x,double y,double t,const Control &a){
    // The centre and local vortex balance drift slowly, keeping the original scene legible.
    double cx=.17*std::sin(t*.146)+.08*std::sin(t*.307+.6);
    double cy=.14*std::sin(t*.176+.8);
    double dx=x-cx,dy=y-cy;
    double r=std::sqrt(sq(dx*1.12)+sq(dy*.86)+.00005);
    double phase=a.curl*1.65;
    double music=.20+.82*std::clamp((a.drive-.32)/.55,0.0,1.0);
    double swell=(.018+.195*a.kick+.044*a.sub)*music;
    double pressure=(ring(r,a.ageA,a.powerA)+ring(r,a.ageB,a.powerB))*music;
    double body=music*(.030*a.sub+.145*a.jaw+.085*a.kick);
    // Offset fields twist different parts of the image in opposing directions.
    double lobe=std::sin(3.5*x+1.2*y+.48*phase)*std::cos(2.3*y-.29*phase);
    double swirl=body*(.93*std::sin(4.0*r-.7*phase)+1.05*lobe)+.093*a.snap*std::exp(-.85*r*r);
    double bodyX=(.50*dy*swirl + body*(.31+.45*a.timbre)*std::sin(3.9*y+.80*phase+1.6*x));
    double bodyY=(-1.22*dx*swirl + body*(.56+.36*(1-a.timbre))*std::sin(4.5*x-.62*phase+1.35*y));
    double crease=std::sin(5.2*y+1.75*x+.45*phase);
    double pulse=.066*pressure/(.32+r);
    double sx=-dx*swell+bodyX+dx*pulse+.059*a.snap*crease;
    double sy=-dy*swell+bodyY+dy*pulse-.047*a.snap*std::cos(5.4*x-.31*phase);
    double rib=.5+.5*std::sin(7.5*x-4.8*y+.60*phase);
    double light=music*(.14*a.kick+.11*a.snare*rib+.065*a.air*rib*rib+.19*std::max(0.0,pressure));
    return {float((softEdge(x,sx)+1)*.5),float((softEdge(y,sy)+1)*.5),float(light)};
}
static bool readAll(uint8_t* dst,size_t n){
    size_t done=0;while(done<n){size_t k=std::fread(dst+done,1,n-done,stdin);if(k==0)return false;done+=k;}return true;
}
template<bool luma> static void warp(const uint8_t* src,uint8_t* dst,int w,int h,int cell,int cols,const std::vector<Vertex>& grid){
    int rows=(h+cell-1)/cell;
    #pragma omp parallel for schedule(static)
    for(int row=0;row<rows;row++){
        int y0=row*cell,bh=std::min(cell,h-y0);
        for(int j=0;j<bh;j++){
            float fy=float(j)/bh;
            for(int col=0;col<cols;col++){
                int x0=col*cell,bw=std::min(cell,w-x0);
                auto &v00=grid[row*(cols+1)+col],&v01=grid[(row+1)*(cols+1)+col];
                auto &v10=grid[row*(cols+1)+col+1],&v11=grid[(row+1)*(cols+1)+col+1];
                auto mix=[fy](float a,float b){return a+fy*(b-a);};
                int ax=int(mix(v00.x,v01.x)*(w-1)*65536),bx=int(mix(v10.x,v11.x)*(w-1)*65536);
                int ay=int(mix(v00.y,v01.y)*(h-1)*65536),by=int(mix(v10.y,v11.y)*(h-1)*65536);
                int ix=(bx-ax)/bw,iy=(by-ay)/bw;
                int strength=int(mix(v00.light,v01.light)*65536);
                int delta=(int(mix(v10.light,v11.light)*65536)-strength)/bw;
                uint8_t *out=dst+(y0+j)*w+x0;
                for(int i=0;i<bw;i++,ax+=ix,ay+=iy,strength+=delta){
                    int px=std::min(ax>>16,w-2),py=std::min(ay>>16,h-2);
                    int fx=(ax>>8)&255,fracY=(ay>>8)&255;
                    const uint8_t* p=src+py*w+px;
                    int top=(p[0]<<8)+(p[1]-p[0])*fx;
                    int bottom=(p[w]<<8)+(p[w+1]-p[w])*fx;
                    int val=(top*(256-fracY)+bottom*fracY+32768)>>16;
                    if constexpr(luma){ val+=((strength>>8)*std::max(0,109-std::abs(val-126)))>>8; }
                    out[i]=uint8_t(val);
                }
            }
        }
    }
}
int main(int argc,char** argv){
    if(argc!=6)return 2;
    int w=std::atoi(argv[1]),h=std::atoi(argv[2]),start=std::atoi(argv[3]),count=std::atoi(argv[4]);
    if(w<=0||h<=0||((w|h)&1)||start<0||count<=0)return 2;
    std::ifstream c(argv[5],std::ios::binary);if(!c)return 2;c.seekg(size_t(start)*sizeof(Control));
    int cell=std::max(6,2*(w/160)),cols=(w+cell-1)/cell,rows=(h+cell-1)/cell;
    size_t area=size_t(w)*h,bytes=area*3/2;
    std::vector<Vertex> grid((rows+1)*(cols+1));
    std::vector<uint8_t> src(bytes),dst(bytes);
    for(int f=0;f<count;f++){
        Control a{};if(!c.read(reinterpret_cast<char*>(&a),sizeof(a))||!readAll(src.data(),bytes))return 3;
        double t=(start+f)/60.0;
        for(int row=0;row<=rows;row++)for(int col=0;col<=cols;col++)
            grid[row*(cols+1)+col]=mapPoint(2.0*std::min(col*cell,w)/w-1,2.0*std::min(row*cell,h)/h-1,t,a);
        warp<true>(src.data(),dst.data(),w,h,cell,cols,grid);
        warp<false>(src.data()+area,dst.data()+area,w/2,h/2,cell/2,cols,grid);
        warp<false>(src.data()+5*area/4,dst.data()+5*area/4,w/2,h/2,cell/2,cols,grid);
        if(std::fwrite(dst.data(),1,bytes,stdout)!=bytes)return 4;
    }
    return std::fflush(stdout)==0 ? 0:4;
}
