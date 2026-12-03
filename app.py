"""PDF Sign Studio — localhost-only PDF form filling and signature stamping."""
import base64, io, json, os, re, secrets, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import pymupdf as fitz
from PIL import Image
ROOT = Path(__file__).resolve().parent
MAX_PDF = 40*1024*1024
MAX_REQUEST = 60*1024*1024
DOCS = {}; LOCK = threading.Lock(); TTL = 7200
PORT = 8765

def b64(data): return base64.b64encode(data).decode('ascii')
def decode(data): return base64.b64decode(data, validate=True)
def lookup(key):
    with LOCK:
        item = DOCS.get(key)
        if not item or time.monotonic()-item[1]>TTL: raise ValueError('Document expired. Reopen the original PDF.')
        DOCS[key] = (item[0], time.monotonic())
        return item[0]

def open_pdf(data):
    doc = fitz.open(stream=data, filetype='pdf')
    if doc.needs_pass: doc.close(); raise ValueError('Password-protected PDFs are not supported. Open an unlocked copy.')
    if not len(doc) or len(doc)>500: doc.close(); raise ValueError('PDF must contain 1–500 pages.')
    return doc

def export_pdf(data, marks, field_values=None):
    if not isinstance(marks,list) or len(marks)>3000: raise ValueError('Too many items.')
    field_values = field_values if isinstance(field_values,dict) else {}
    with open_pdf(data) as doc:
        for page_index,p in enumerate(doc):
            for widget_index,widget in enumerate(p.widgets() or []):
                field_id=f'{page_index}:{widget_index}'
                if field_id in field_values and widget.field_type_string in ('Text','ComboBox','ListBox'):
                    widget.field_value=str(field_values[field_id])[:3000]
                    widget.update()
        # Bake updated widgets so their values remain visible in ordinary PDF viewers.
        doc.bake(annots=False, widgets=True)
        for m in marks:
            p = doc[int(m['page'])]; x,y,w,h = [float(m[k]) for k in ('x','y','w','h')]
            if not (0<=x<=p.rect.width and 0<=y<=p.rect.height and 0<w<=p.rect.width-x+0.1 and 0<h<=p.rect.height-y+0.1): raise ValueError('An item is outside its page. Move it inside and try again.')
            rect = fitz.Rect(x,y,x+w,y+h)*p.derotation_matrix
            rgb = tuple(int(m.get('color','#172033')[i:i+2],16)/255 for i in (1,3,5))
            kind=m['kind']
            if kind=='image':
                raw=decode(m['data'].split(',',1)[1]);
                if len(raw)>4*1024*1024: raise ValueError('Signature image is too large.')
                with Image.open(io.BytesIO(raw)) as im:
                    if im.width*im.height>4000000: raise ValueError('Signature image dimensions are too large.')
                    im=im.convert('RGBA'); out=io.BytesIO(); im.save(out,format='PNG')
                p.insert_image(rect,stream=out.getvalue(),rotate=p.rotation,keep_proportion=False,overlay=True)
            elif kind=='erase':
                p.draw_rect(rect,color=None,fill=(1,1,1),overlay=True)
            elif kind=='check':
                points=[fitz.Point(x+w*.15,y+h*.52),fitz.Point(x+w*.42,y+h*.80),fitz.Point(x+w*.88,y+h*.14)]
                p.draw_polyline([pt*p.derotation_matrix for pt in points],color=rgb,width=max(1,h*.10),overlay=True)
            elif kind=='text':
                value=str(m.get('text',''))[:3000]; size_px=float(m.get('size',12))
                if not 0<size_px<=10000: size_px=12
                size=size_px*0.75
                if any(ord(c)>255 and c not in '–—’‘“”€•' for c in value): raise ValueError('Some text characters are unsupported. Use standard Latin letters and numbers.')
                # Match the browser's top-aligned single/multi-line overlay.
                font=fitz.Font('helv'); lines=[]
                for paragraph in value.split('\n'):
                    line=''
                    for word in paragraph.split():
                        candidate=word if not line else line+' '+word
                        if font.text_length(candidate,fontsize=size)<=w:
                            line=candidate; continue
                        if line: lines.append(line); line=''
                        part=''
                        for char in word:
                            if part and font.text_length(part+char,fontsize=size)>w:
                                lines.append(part); part=char
                            else: part+=char
                        line=part
                    lines.append(line)
                # Keep text exportable even when an older or manually resized box
                # is shorter than its wrapped contents. Expand upward on the page;
                # shrink only when the complete block cannot fit on one page.
                line_span=1+1.2*max(0,len(lines)-1)
                size=min(size,max(0.1,(p.rect.height-1)/line_span))
                needed_height=size*line_span
                h=max(h,needed_height)
                if h>p.rect.height:
                    h=p.rect.height
                if y+h>p.rect.height:
                    y=max(0,p.rect.height-h)
                for i,line in enumerate(lines):
                    p.insert_text(fitz.Point(x,y+size*(1+i*1.2))*p.derotation_matrix,line,fontsize=size,fontname='helv',color=rgb,rotate=p.rotation,overlay=True)
            else: raise ValueError('Unsupported item type.')
        return doc.tobytes(garbage=4,deflate=True)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,data,typ='application/json'):
        if isinstance(data,dict): data=json.dumps(data).encode()
        self.send_response(status); self.send_header('Content-Type',typ); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'"); self.end_headers(); self.wfile.write(data)
    def valid_host(self): return self.headers.get('Host') in (f'127.0.0.1:{PORT}',f'localhost:{PORT}')
    def do_GET(self):
        if not self.valid_host(): return self.reply(403,{'error':'Local access only.'})
        files={'/':('index.html','text/html; charset=utf-8'),'/style.css':('style.css','text/css'),'/main.js':('main.js','text/javascript')}
        if self.path not in files: return self.reply(404,{'error':'Not found'})
        name,mime=files[self.path]; self.reply(200,(ROOT/name).read_bytes(),mime)
    def do_POST(self):
        if not self.valid_host() or self.headers.get('Origin') not in (None,f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}') or self.headers.get('Content-Type')!='application/json': return self.reply(403,{'error':'Local requests only.'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n<=0 or n>MAX_REQUEST: raise ValueError('Request too large.')
            q=json.loads(self.rfile.read(n))
            if self.path=='/api/open':
                data=decode(q['pdf']);
                if len(data)>MAX_PDF: raise ValueError('PDF exceeds the 40 MB limit.')
                with open_pdf(data) as doc:
                    pages=[]
                    for page_index,p in enumerate(doc):
                        fields=[]
                        for widget_index,w in enumerate(p.widgets() or []):
                            if w.field_type_string not in ('Text','ComboBox','ListBox'): continue
                            r=w.rect
                            fields.append({'id':f'{page_index}:{widget_index}','name':w.field_name or '', 'type':w.field_type_string,'x':r.x0,'y':r.y0,'w':r.width,'h':r.height,'value':str(w.field_value or '')})
                        pages.append({'w':p.rect.width,'h':p.rect.height,'fields':fields})
                key=secrets.token_urlsafe(24)
                with LOCK:
                    for k in list(DOCS):
                        if time.monotonic()-DOCS[k][1]>TTL: del DOCS[k]
                    if len(DOCS)>=8: raise ValueError('Too many open documents. Close an old document or restart the app.')
                    DOCS[key]=(data,time.monotonic())
                return self.reply(200,{'id':key,'pages':pages})
            if self.path=='/api/close':
                with LOCK: DOCS.pop(q['id'],None)
                return self.reply(200,{'ok':True})
            if self.path=='/api/page':
                with open_pdf(lookup(q['id'])) as doc:
                    p=doc[int(q['page'])]; scale=min(2.0,1800/max(p.rect.width,p.rect.height)); pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False)
                    return self.reply(200,pix.tobytes('png'),'image/png')
            if self.path=='/api/export': return self.reply(200,export_pdf(lookup(q['id']),q.get('marks'),q.get('fields')),'application/pdf')
            return self.reply(404,{'error':'Not found'})
        except Exception as e: return self.reply(400,{'error':str(e) or 'Unable to process PDF.'})

if __name__=='__main__':
    url=f'http://127.0.0.1:{PORT}/'; server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    print(f'PDF Sign Studio: {url}\nPress Ctrl+C to stop. Files are processed only on this computer.',flush=True)
    if '--no-browser' not in __import__('sys').argv: threading.Timer(.5,lambda:webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: server.server_close()
