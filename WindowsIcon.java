import java.awt.*;
import java.awt.geom.RoundRectangle2D;
import java.awt.image.BufferedImage;
import java.nio.file.*;
import java.io.*;
import java.nio.*;
import javax.imageio.ImageIO;
import java.util.regex.*;

class WindowsIcon {
    public static void main(String[] args) throws Exception {
        String xml=Files.readString(Path.of("res/drawable/journal.xml"));
        int[] sizes={16,20,24,32,40,48,64,96,128,256};
        ByteBuffer out=ByteBuffer.allocate(1000000).order(ByteOrder.LITTLE_ENDIAN);
        out.putInt(65536).putShort((short)sizes.length);
        int offset=6+sizes.length*16;
        for(int size:sizes){
            BufferedImage im=new BufferedImage(size,size,BufferedImage.TYPE_INT_ARGB);
            Graphics2D g=im.createGraphics();
            g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
            g.scale(size/80.,size/80.);
            g.setColor(Color.decode("#0B1D30"));
            g.fillRoundRect(0,0,80,80,30,30);
            g.translate(-12,-14);
            for(String line:xml.split("\n")){
                if(!line.contains("pathData"))continue;
                g.setColor(Color.decode(line.substring(line.indexOf('#'),line.indexOf('#')+7)));
                Matcher numbers=Pattern.compile("[0-9]+").matcher(line.substring(line.indexOf("pathData")));
                int[] a=new int[8];
                for(int i=0;i<a.length;i++){numbers.find();a[i]=Integer.parseInt(numbers.group());}
                int radius=a[3];
                g.fill(new RoundRectangle2D.Double(a[0]-radius,a[1],a[2]+radius*2,a[7]+radius*2,radius*2,radius*2));
            }
            g.dispose();
            ByteArrayOutputStream png=new ByteArrayOutputStream();
            ImageIO.write(im,"png",png);
            out.put((byte)size).put((byte)size).putShort((short)0).putShort((short)1).putShort((short)32);
            out.putInt(png.size()).putInt(offset);
            System.arraycopy(png.toByteArray(),0,out.array(),offset,png.size());
            offset+=png.size();
        }
        Files.write(Path.of("journal.ico"),java.util.Arrays.copyOf(out.array(),offset));
    }
}