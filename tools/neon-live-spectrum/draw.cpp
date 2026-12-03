#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include "art.hpp"

static void require(bool x,const char* text){if(!x)throw std::runtime_error(text);}
static GLuint program(const char* vs,const char* fs){
 auto compile=[](GLenum kind,const char* src){GLuint sh=glCreateShader(kind);glShaderSource(sh,1,&src,nullptr);glCompileShader(sh);
  GLint ok=0;glGetShaderiv(sh,GL_COMPILE_STATUS,&ok);if(!ok){char err[4096];glGetShaderInfoLog(sh,sizeof(err),nullptr,err);throw std::runtime_error(err);}return sh;};
 GLuint v=compile(GL_VERTEX_SHADER,vs),f=compile(GL_FRAGMENT_SHADER,fs),p=glCreateProgram();
 glAttachShader(p,v);glAttachShader(p,f);glLinkProgram(p);GLint ok;glGetProgramiv(p,GL_LINK_STATUS,&ok);require(ok,"Shader link failed");glDeleteShader(v);glDeleteShader(f);return p;
}
const char* vertex=R"(#version 300 es
precision highp float;
layout(location=0) in vec3 pos;layout(location=1) in vec3 color;layout(location=2) in vec2 uv;
uniform vec3 eye,rightV,upV,front;uniform vec2 lens;uniform int flatMode;
out mediump vec3 col;out mediump vec2 tex;
void main(){tex=uv;if(flatMode==1){gl_Position=vec4(pos,1.0);col=color;return;}
vec3 q=pos-eye;float z=dot(q,front);gl_Position=vec4(lens.x*dot(q,rightV),lens.y*dot(q,upV),z*1.00334-.200334,z);
col=color*clamp(1.-.029*max(z-12.,0.),.27,1.);})";
const char* frag=R"(#version 300 es
precision mediump float;in mediump vec3 col;in mediump vec2 tex;layout(location=0) out vec4 pixel;
uniform int sprite;void main(){float k=1.;if(sprite==1){float r=dot(tex,tex);k=max(0.,1.-r);k=k*k*k;}pixel=vec4(col*k,1.);})";
const char* fullVS=R"(#version 300 es
precision highp float;out vec2 uv;void main(){vec2 p=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2));uv=p;gl_Position=vec4(p*2.-1.,0.,1.);})";
const char* blurFS=R"(#version 300 es
precision mediump float;in highp vec2 uv;layout(location=0)out vec4 pixel;uniform sampler2D pic;uniform highp vec2 dir;uniform int extract;
void main(){vec3 s=texture(pic,uv).rgb*.227027;
s+=(texture(pic,uv+1.384615*dir).rgb+texture(pic,uv-1.384615*dir).rgb)*.316216;
s+=(texture(pic,uv+3.230769*dir).rgb+texture(pic,uv-3.230769*dir).rgb)*.070270;
if(extract==1)s=max(s-vec3(.072),vec3(0.));pixel=vec4(s,1.);})";
const char* compose=R"(#version 300 es
precision mediump float;in highp vec2 uv;layout(location=0)out vec4 pixel;uniform sampler2D pic;uniform sampler2D glow;
void main(){highp vec2 p=vec2(uv.x,1.-uv.y);vec3 c=texture(pic,p).rgb,b=texture(glow,p).rgb;pixel=vec4(c+(1.-c)*b*1.04,1.);})";
struct Target{GLuint fbo=0,tex=0;int w,h;
 Target(int w,int h,bool depth):w(w),h(h){glGenFramebuffers(1,&fbo);glBindFramebuffer(GL_FRAMEBUFFER,fbo);glGenTextures(1,&tex);glBindTexture(GL_TEXTURE_2D,tex);
 glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,w,h,0,GL_RGBA,GL_UNSIGNED_BYTE,nullptr);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
 glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
 glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,tex,0);
 if(depth){GLuint rb;glGenRenderbuffers(1,&rb);glBindRenderbuffer(GL_RENDERBUFFER,rb);glRenderbufferStorage(GL_RENDERBUFFER,GL_DEPTH_COMPONENT24,w,h);glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_DEPTH_ATTACHMENT,GL_RENDERBUFFER,rb);}
 require(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE,"Framebuffer incomplete");}
 void use(){glBindFramebuffer(GL_FRAMEBUFFER,fbo);glViewport(0,0,w,h);}
};
static void set3(GLuint p,const char*name,V v){glUniform3f(glGetUniformLocation(p,name),v.x,v.y,v.z);}
static void tex(GLuint p,const char*n,GLuint t,int i){glActiveTexture(GL_TEXTURE0+i);glBindTexture(GL_TEXTURE_2D,t);glUniform1i(glGetUniformLocation(p,n),i);}
int main(int argc,char**argv){try{
 if(argc!=6)throw std::runtime_error("draw score width height start count");
 std::ifstream in(argv[1],std::ios::binary|std::ios::ate);require(bool(in),"Missing audio score");
 size_t size=in.tellg();require(size%sizeof(Score)==0,"Bad score length");std::vector<Score> scores(size/sizeof(Score));in.seekg(0);in.read((char*)scores.data(),size);
 int w=std::stoi(argv[2]),h=std::stoi(argv[3]),start=std::stoi(argv[4]),count=std::stoi(argv[5]);
 require(w>0&&h>0&&start>=0&&count>0&&size_t(start+count)<=scores.size(),"Invalid render range");
 EGLDisplay d=eglGetPlatformDisplay(0x31DD,EGL_DEFAULT_DISPLAY,nullptr);EGLint ma,mi;require(eglInitialize(d,&ma,&mi),"EGL initialization failed");require(eglBindAPI(EGL_OPENGL_ES_API),"EGL API failed");
 EGLint attr[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES3_BIT,EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_NONE},nc;EGLConfig cfg;require(eglChooseConfig(d,attr,&cfg,1,&nc)&&nc,"Missing EGL config");EGLint ca[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
 auto ctx=eglCreateContext(d,cfg,EGL_NO_CONTEXT,ca);EGLint pa[]={EGL_WIDTH,1,EGL_HEIGHT,1,EGL_NONE};auto surf=eglCreatePbufferSurface(d,cfg,pa);require(eglMakeCurrent(d,surf,surf,ctx),"EGL context failed");
 GLuint geo=program(vertex,frag),blur=program(fullVS,blurFS),post=program(fullVS,compose);Target scene(w,h,true),tiny(std::max(2,w/6),std::max(2,h/6),false),tmp(tiny.w,tiny.h,false),bloom(tiny.w,tiny.h,false),final(w,h,false);
 GLuint vao,vbo;glGenVertexArrays(1,&vao);glBindVertexArray(vao);glGenBuffers(1,&vbo);glBindBuffer(GL_ARRAY_BUFFER,vbo);
 for(int i=0;i<3;i++){glEnableVertexAttribArray(i);glVertexAttribPointer(i,i==2?2:3,GL_FLOAT,GL_FALSE,sizeof(Vert),(void*)(uintptr_t(i)*sizeof(V)));}
 std::vector<unsigned char> pixels(size_t(w)*h*4);glPixelStorei(GL_PACK_ALIGNMENT,1);
 std::cerr<<glGetString(GL_RENDERER)<<", frames "<<start<<" to "<<start+count-1<<"\n";
 for(int n=start;n<start+count;n++){Art art(scores.data(),scores.size(),n);art.build();scene.use();glDisable(GL_BLEND);glDisable(GL_CULL_FACE);glDepthMask(GL_TRUE);glClearColor(.005f,.008f,.015f,1);glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);glUseProgram(geo);
 set3(geo,"eye",art.cam.eye);set3(geo,"rightV",art.cam.right);set3(geo,"upV",art.cam.up);set3(geo,"front",art.cam.front);float focal=1/std::tan(art.cam.fov*PI/360);
 glUniform2f(glGetUniformLocation(geo,"lens"),focal*h/w,focal);
 auto paint=[&](const Mesh&m,int flat,int sprite){if(m.empty())return;glUniform1i(glGetUniformLocation(geo,"flatMode"),flat);glUniform1i(glGetUniformLocation(geo,"sprite"),sprite);glBufferData(GL_ARRAY_BUFFER,m.size()*sizeof(Vert),m.data(),GL_STREAM_DRAW);glDrawArrays(GL_TRIANGLES,0,m.size());};
 glDisable(GL_DEPTH_TEST);paint(art.back,1,0);glEnable(GL_DEPTH_TEST);glDepthFunc(GL_LEQUAL);paint(art.solid,0,0);
 glDepthMask(GL_FALSE);glEnable(GL_BLEND);glBlendFunc(GL_ONE,GL_ONE);paint(art.wire,0,0);paint(art.lights,0,1);
 glDisable(GL_DEPTH_TEST);paint(art.overlay,1,0);glDisable(GL_BLEND);
 glBindFramebuffer(GL_READ_FRAMEBUFFER,scene.fbo);glBindFramebuffer(GL_DRAW_FRAMEBUFFER,tiny.fbo);glBlitFramebuffer(0,0,w,h,0,0,tiny.w,tiny.h,GL_COLOR_BUFFER_BIT,GL_LINEAR);
 glUseProgram(blur);tmp.use();tex(blur,"pic",tiny.tex,0);glUniform2f(glGetUniformLocation(blur,"dir"),1.7f/tiny.w,0);glUniform1i(glGetUniformLocation(blur,"extract"),1);glDrawArrays(GL_TRIANGLES,0,3);
 bloom.use();tex(blur,"pic",tmp.tex,0);glUniform2f(glGetUniformLocation(blur,"dir"),0,1.7f/tiny.h);glUniform1i(glGetUniformLocation(blur,"extract"),0);glDrawArrays(GL_TRIANGLES,0,3);
 glUseProgram(post);final.use();tex(post,"pic",scene.tex,0);tex(post,"glow",bloom.tex,1);glDrawArrays(GL_TRIANGLES,0,3);
 glReadPixels(0,0,w,h,GL_RGBA,GL_UNSIGNED_BYTE,pixels.data());require(glGetError()==GL_NO_ERROR,"Render error");
 if(std::fwrite(pixels.data(),1,pixels.size(),stdout)!=pixels.size())return 3;
 }
 return std::fflush(stdout)!=0;
 } catch(const std::exception &err){std::cerr<<err.what()<<'\n';return 1;}}
