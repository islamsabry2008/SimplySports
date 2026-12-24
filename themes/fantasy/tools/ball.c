// Ray-traced football (truncated icosahedron projected on a sphere), perspective camera.
// Build: gcc -O3 -march=native -ffast-math -shared -fPIC -o ball.so ball.c -lm
#include <math.h>
#include <string.h>
#include <stdlib.h>
typedef struct { float x,y,z; } v3;
static inline float dot(v3 a, v3 b){ return a.x*b.x+a.y*b.y+a.z*b.z; }
static inline v3 add(v3 a, v3 b){ v3 r={a.x+b.x,a.y+b.y,a.z+b.z}; return r; }
static inline v3 mul(v3 a, float s){ v3 r={a.x*s,a.y*s,a.z*s}; return r; }
static inline v3 nrm(v3 a){ float l=sqrtf(dot(a,a)); return mul(a,1.f/(l>1e-9f?l:1e-9f)); }
static inline float clampf(float v,float a,float b){ return v<a?a:(v>b?b:v); }
static inline float smooth(float a,float b,float x){ float t=clampf((x-a)/(b-a),0,1); return t*t*(3-2*t); }
static v3 F[32]; static float H[32]; static int nF=0;
void set_faces(const float *f, int n){ nF=n; for(int i=0;i<n;i++){ F[i].x=f[i*4]; F[i].y=f[i*4+1]; F[i].z=f[i*4+2]; H[i]=1.f/f[i*4+3]; } }
// classify direction d (ball space): best face, seam distance (radians), second best face
static inline int classify(v3 d, float *seam, int *other){
  float best=-9; int bi=0;
  for(int i=0;i<nF;i++){ float v=dot(d,F[i])*H[i]; if(v>best){best=v;bi=i;} }
  float md=9; int mo=0; v3 fa=mul(F[bi],H[bi]);
  for(int i=0;i<nF;i++) if(i!=bi){
    if(dot(F[i],F[bi])<0.6f) continue;
    v3 fb=mul(F[i],-H[i]); v3 m=add(fa,fb); float l=sqrtf(dot(m,m)); float s=dot(d,m)/l; if(s<md){md=s;mo=i;}
  }
  *seam=md; *other=mo; return bi;
}
/* out: h*w*4 float, linear-ish 0..1 rgb + alpha.  M: 9 floats, view->ball rotation.
   par: [0]=D camera distance (sphere radii), [1]=style (0 night glass, 1 classic), [2]=seam glow, [3]=highlight face (-1 none),
        [4]=bevel, [5]=R (sphere silhouette radius in px), [6],[7]=centre px, [8] = lit panels mask style */
void render(int w,int h,const float *M,const float *par,int ss,float *out){
  float D=par[0]; int style=(int)par[1]; float glow=par[2]; float bevel=par[4]; float Rpx=par[5], cx=par[6], cy=par[7];
  float f=sqrtf(D*D-1.f);           // silhouette at radius 1
  v3 L1=nrm((v3){-0.55f,0.62f,0.62f}), L2=nrm((v3){0.62f,0.55f,0.50f}), L3=nrm((v3){0.10f,-0.75f,0.10f}), L4=nrm((v3){-0.10f,-0.55f,0.60f});   // key, second, floor glow; fill light of the classic ball
  #pragma omp parallel for schedule(dynamic,8)
  for(int y=0;y<h;y++) for(int x=0;x<w;x++){
    float ar=0,ag=0,ab=0,aa=0;
    for(int sy=0;sy<ss;sy++) for(int sx=0;sx<ss;sx++){
      float u=(x+(sx+.5f)/ss-cx)/Rpx, v=-(y+(sy+.5f)/ss-cy)/Rpx;
      // ray from camera (0,0,D) through screen point: dir=(u/f, v/f, -1)
      v3 dir=nrm((v3){u/f,v/f,-1.f}); float b=D*dir.z; float disc=b*b-(D*D-1.f);
      if(disc<0) continue;
      float t=-b-sqrtf(disc); v3 n={dir.x*t,dir.y*t,D+dir.z*t};
      v3 d={M[0]*n.x+M[1]*n.y+M[2]*n.z, M[3]*n.x+M[4]*n.y+M[5]*n.z, M[6]*n.x+M[7]*n.y+M[8]*n.z};
      float s; int o; int fi=classify(d,&s,&o); int pent=fi<12;
      // bevel: tilt the normal towards the seam close to it
      v3 nb=n;
      { v3 fa=mul(F[fi],H[fi]); v3 m=nrm(add(fa,mul(F[o],-H[o])));   // points inwards (ball space)
        v3 mv={M[0]*m.x+M[3]*m.y+M[6]*m.z, M[1]*m.x+M[4]*m.y+M[7]*m.z, M[2]*m.x+M[5]*m.y+M[8]*m.z};
        float k=bevel*expf(-s/0.030f); nb=nrm(add(n,mul(mv,-k))); }
      v3 V=mul(dir,-1); float nv=clampf(dot(nb,V),0,1);
      float d1=clampf(dot(nb,L1),0,1), d2=clampf(dot(nb,L2),0,1), d3=clampf(dot(nb,L3),0,1);
      v3 h1=nrm(add(L1,V)), h2=nrm(add(L2,V));
      float s1=powf(clampf(dot(nb,h1),0,1),90), s2=powf(clampf(dot(nb,h2),0,1),70);
      float wide1=powf(clampf(dot(nb,h1),0,1),10);
      float fres=powf(1-nv,3.0f);
      float r,g,bl;
      float cd=dot(d,F[fi]);               // cos of the angle to the panel centre
      if(style==0){
        // night glass: navy hexagons, violet-black pentagons, neon seams
        float inner=smooth(0.0f,0.16f,s);
        if(pent){ r=.030f+.030f*inner; g=.022f+.018f*inner; bl=.085f+.070f*inner; }
        else    { r=.040f+.052f*inner; g=.080f+.105f*inner; bl=.190f+.235f*inner; }
        float spot=.50f+.86f*smooth(.36f,.99f,n.z);
        float li=(.34f+.62f*d1+.52f*d2+.12f*d3)*spot;
        r*=li; g*=li; bl*=li;
        r+=.20f*s1+.17f*s2; g+=.25f*s1+.18f*s2; bl+=.34f*s1+.27f*s2;
        r+=.022f*wide1; g+=.036f*wide1; bl+=.070f*wide1;
        // limb darkening + coloured rim lights
        float limb=.22f+.78f*powf(nv,.65f); r*=limb; g*=limb; bl*=limb;
        float rl=clampf(.5f-.5f*n.x,0,1);
        r+=fres*(.10f*rl+.55f*(1-rl)); g+=fres*(.55f*rl+.12f*(1-rl)); bl+=fres*(.95f*rl+.85f*(1-rl));
        // seam: dark groove with a bright neon core
        float groove=smooth(.004f,.017f,s); r*=.25f+.75f*groove; g*=.25f+.75f*groove; bl*=.25f+.75f*groove;
        float core=expf(-(s*s)/(2*.0042f*.0042f)), halo=expf(-s/.024f);
        float gl=glow*(.35f+.65f*nv);
        float hue=clampf(.5f+.5f*n.y-.25f*n.x,0,1);     // cyan (top-left) to violet (bottom-right)
        float cr=.55f*(1-hue)+.12f*hue, cg=.32f*(1-hue)+.86f*hue, cb=1.f;
        r+=gl*cr*(core*.85f+halo*.16f); g+=gl*cg*(core*.85f+halo*.16f); bl+=gl*cb*(core*.85f+halo*.16f);
        if(pent){ float q=fabsf(s-.085f); float ln=expf(-(q*q)/(2*.0028f*.0028f)); r+=gl*.55f*ln*.45f; g+=gl*.25f*ln*.45f; bl+=gl*.95f*ln*.45f; }
      } else {
        // classic leather: pearl hexagons, black pentagons, stitched seams
        float inner=smooth(0.0f,0.14f,s);
        if(pent){ r=.045f+.02f*inner; g=.047f+.02f*inner; bl=.075f+.03f*inner; }
        else    { r=.62f+.16f*inner; g=.67f+.16f*inner; bl=.78f+.15f*inner; }
        // enough fill light from below for dark text on the lower panels
        float spot=.72f+.40f*smooth(.30f,.99f,n.z), d4=clampf(dot(nb,L4),0,1);
        float li=(.24f+.40f*d1+.38f*d2+.40f*d4)*spot;
        r*=li; g*=li; bl*=li*1.05f;
        r+=.22f*s1+.12f*s2; g+=.23f*s1+.13f*s2; bl+=.25f*s1+.15f*s2;
        float limb=.34f+.66f*powf(nv,.8f); r*=limb; g*=limb; bl*=limb;
        float rl=clampf(.5f-.5f*n.x,0,1);
        r+=fres*(.05f*rl+.35f*(1-rl)); g+=fres*(.30f*rl+.10f*(1-rl)); bl+=fres*(.55f*rl+.55f*(1-rl));
        float groove=smooth(.002f,.013f,s); r*=.18f+.82f*groove; g*=.18f+.82f*groove; bl*=.24f+.76f*groove;
      }
      ar+=clampf(r,0,1); ag+=clampf(g,0,1); ab+=clampf(bl,0,1); aa+=1;
    }
    float *p=out+4*(y*w+x); float k=1.f/(ss*ss);
    if(aa>0){ p[0]=ar/aa; p[1]=ag/aa; p[2]=ab/aa; } else { p[0]=p[1]=p[2]=0; }
    p[3]=aa*k;
  }
}
