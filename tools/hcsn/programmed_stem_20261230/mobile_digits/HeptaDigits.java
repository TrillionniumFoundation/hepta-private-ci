import java.io.EOFException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.Arrays;

/** Offline HIA Q24 templates. Reads one fixed frame and never publishes state. */
public final class HeptaDigits {
    private static final int WIDTH = 384;
    private static final int Q = 1 << 24;
    private static final int KEY_BYTES = 120 * WIDTH * 4;
    private static final int TEST_BYTES = 60 * WIDTH * 4;
    private static final String KEYS = "9ed739d908da806c021146b0e6eff25644555d5ca663f5b27ef481e04b884ab5";
    private static final String TEST = "aa1449ca4c175d848ae963223b3f4d83dfd3f5a8549c902dbf7f301d7a63872d";
    private static final String DENY = "\"authority\":\"DENY_ALL\",\"external_actions\":0,\"persisted\":false";
    private static final String HEX = "0123456789abcdef";

    private static void require(boolean ok) {
        if (!ok) throw new IllegalArgumentException();
    }

    private static String hex(byte[] b) {
        StringBuilder s = new StringBuilder(b.length * 2);
        for (byte x : b) {
            s.append(HEX.charAt((x >>> 4) & 15));
            s.append(HEX.charAt(x & 15));
        }
        return s.toString();
    }

    private static String hash(byte[] b) throws Exception {
        return hex(MessageDigest.getInstance("SHA-256").digest(b));
    }

    private static byte[] read(InputStream in, int n) throws Exception {
        byte[] b = new byte[n];
        int done = 0;
        while (done < n) {
            int m = in.read(b, done, n - done);
            if (m <= 0) throw new EOFException();
            done += m;
        }
        return b;
    }

    private static int le32(byte[] b, int p) {
        return (b[p] & 255) | ((b[p+1] & 255) << 8) | ((b[p+2] & 255) << 16) | (b[p+3] << 24);
    }

    private static int[] unpack(byte[] b, String pin) throws Exception {
        require(pin.equals(hash(b)));
        int[] a = new int[b.length / 4];
        for (int i = 0; i < a.length; ++i) {
            int v = le32(b, i * 4);
            require(v >= -Q && v <= Q);
            a[i] = v;
        }
        return a;
    }

    private static String intsHash(int[] a) throws Exception {
        MessageDigest d = MessageDigest.getInstance("SHA-256");
        for (int v : a) {
            for (int i = 0; i < 4; ++i) d.update((byte)(v >>> (8*i)));
        }
        return hex(d.digest());
    }

    // At most 384 * 2^48 in magnitude, including every intermediate sum.
    private static long dot(int[] weights, int w, int[] inputs, int x) {
        long sum = 0;
        for (int i = 0; i < WIDTH; ++i) sum += (long)weights[w+i] * inputs[x+i];
        return sum;
    }

    private static int best(long[] scores, int base) {
        int index = 0;
        boolean tie = false;
        for (int j = 1; j < 10; ++j) {
            if (scores[base+j] > scores[base+index]) {
                index = j;
                tie = false;
            } else if (scores[base+j] == scores[base+index]) {
                tie = true;
            }
        }
        return tie ? -1 : index;
    }

    private static String classify(int[] weights, int[] inputs, int[] winners) throws Exception {
        long[] scores = new long[4*60*10];
        for (int row = 0; row < 60; ++row) {
            int mode = (row / 10) % 3;
            for (int k = 0; k < 4; ++k) {
                int base = (k*60+row)*10;
                for (int d = 0; d < 10; ++d) {
                    int w = ((mode*4+k)*10+d)*WIDTH;
                    long s = dot(weights, w, inputs, row*WIDTH);
                    scores[base+d] = k == 0 ? s : Math.max(scores[base-600+d],s);
                }
                winners[k*60+row] = best(scores,base);
            }
        }
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        for (long s : scores) {
            for (int i = 0; i < 8; ++i) sha.update((byte)(s >>> (8*i)));
        }
        return hex(sha.digest());
    }

    private static int agree(int pen, int optical, int voice) {
        return pen >= 0 && pen < 10 && pen == optical && pen == voice ? pen : -1;
    }

    // The pinned lab fixture defines a group and a slot. Match only
    // equal ordinals across modalities. This carries no real-world source proof.
    private static int join(int[] labels, int k, int a, int b, int c) {
        if (a != b || b != c) return -1;
        int i = k*60 + (a/10)*30 + a%10;
        return agree(labels[i],labels[i+10],labels[i+20]);
    }

    private static void tally(int[] state, int v) {
        ++state[v < 0 ? 10 : v];
    }

    private static void swapOpticalZeroOne(int[] w) {
        for (int k = 0; k < 4; ++k) {
            int a = ((4+k)*10)*WIDTH;
            for (int j = 0; j < WIDTH; ++j) {
                int t = w[a+j];
                w[a+j] = w[a+WIDTH+j];
                w[a+WIDTH+j] = t;
            }
        }
    }

    private static String run(InputStream in) throws Exception {
        byte[] tag = {72,77,68,71,48,48,48,49};
        require(Arrays.equals(read(in,8),tag));
        require(le32(read(in,4),0)==KEY_BYTES && le32(read(in,4),0)==TEST_BYTES);
        require(hex(read(in,32)).equals(KEYS) && hex(read(in,32)).equals(TEST));
        int[] weights = unpack(read(in,KEY_BYTES),KEYS);
        int[] inputs = unpack(read(in,TEST_BYTES),TEST);
        require(in.read()==-1);
        long[] check = new long[10];
        require(best(check,0)==-1 && agree(1,1,2)==-1 && agree(-1,-1,-1)==-1);
        check[8] = 1;
        require(best(check,0)==8);
        int[] labels = new int[240];
        String scores = classify(weights,inputs,labels);
        int[] fused = new int[80];
        int[] accepted = new int[8];
        for (int k = 0; k < 4; ++k) {
            for (int a = 0; a < 20; ++a) {
                int result = join(labels,k,a,a,a);
                fused[20*k+a] = result;
                if (result>=0) ++accepted[2*k+a/10];
            }
        }
        int wrong = 0;
        int collisions = 0;
        int guarded = 0;
        for (int k = 0; k < 4; ++k) {
            for (int a = 0; a < 20; ++a) {
                for (int b = 0; b < 20; ++b) {
                    for (int c = 0; c < 20; ++c) {
                        if (a==b && b==c) continue;
                        int p = labels[k*60+(a/10)*30+a%10];
                        int o = labels[k*60+(b/10)*30+10+b%10];
                        int v = labels[k*60+(c/10)*30+20+c%10];
                        ++wrong;
                        if (agree(p,o,v)>=0) ++collisions;
                        if (join(labels,k,a,b,c)<0) ++guarded;
                    }
                }
            }
        }
        require(wrong==31920 && guarded==wrong);
        // Two private exercises. Neither state nor a trial weight enters the output model.
        int[] state = new int[11];
        for (int i = 0; i < 37; ++i) tally(state,fused[i]);
        int[] prefix = state.clone();
        for (int i = 37; i < fused.length; ++i) tally(state,fused[i]);
        int[] direct = state.clone();
        System.arraycopy(prefix,0,state,0,state.length);
        require(Arrays.equals(state,prefix) && !Arrays.equals(state,direct));
        for (int i = 37; i < fused.length; ++i) tally(state,fused[i]);
        require(Arrays.equals(state,direct));

        int[] trial = new int[240];
        int changed = 0;
        swapOpticalZeroOne(weights);
        try {
            require(!KEYS.equals(intsHash(weights)));
            require(!scores.equals(classify(weights,inputs,trial)));
            for (int i = 0; i < trial.length; ++i) {
                if (trial[i] != labels[i]) {
                    require((i/10)%3==1);
                    ++changed;
                }
            }
            require(changed>0);
        } finally {
            swapOpticalZeroOne(weights);
        }
        require(KEYS.equals(intsHash(weights)));
        require(scores.equals(classify(weights,inputs,trial)) && Arrays.equals(labels,trial));
        return "{\"schema\":\"hepta.lab.mobile-digits.v1\",\"ok\":true,"+DENY+
            ",\"key_sha256\":\""+KEYS+"\",\"input_sha256\":\""+TEST+"\",\"scores_sha256\":\""+scores+"\""+
            ",\"leaders\":"+Arrays.toString(labels)+",\"fused\":"+Arrays.toString(fused)+
            ",\"accepted\":"+Arrays.toString(accepted)+",\"wrong_regroupings\":"+wrong+
            ",\"raw_regrouping_accepts\":"+collisions+",\"guarded_regrouping_rejections\":"+guarded+
            ",\"state\":"+Arrays.toString(state)+",\"prefix_steps\":37,\"restore_replay_equal\":true"+
            ",\"temporary_weight_changes_to_predictions\":"+changed+",\"weights_restored\":true}";
    }

    public static void main(String[] args) {
        try {
            require(args.length==0);
            System.out.println(run(System.in));
        } catch (Exception e) {
            System.out.println("{\"schema\":\"hepta.lab.mobile-digits.v1\",\"ok\":false,"+DENY+"}");
        }
    }
}
